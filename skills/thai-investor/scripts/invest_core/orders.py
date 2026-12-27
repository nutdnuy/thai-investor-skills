"""Limit orders only. Preview freezes the route, account binding and unit conventions."""

from decimal import Decimal, localcontext
import json
import re
import secrets
import time

from . import brokers
from .broker_common import BrokerError

TTL = 300
SYMBOLS = {
    "webull": r"[A-Z][A-Z0-9.-]{0,14}",
    "settrade": r"[A-Za-z0-9][A-Za-z0-9.&_+-]{0,31}",
    "bitkub": r"[A-Z0-9]{1,20}_THB",
    "innovestx": r"[A-Z0-9]{1,20}_THB",
    "mt5": r"[a-zA-Z0-9#._+/-]{1,64}",
}


def positive(value):
    if (
        not isinstance(value, str)
        or not re.fullmatch(r"(?:0|[1-9][0-9]{0,13})(?:\.[0-9]{1,16})?", value)
        or Decimal(value) <= 0
    ):
        raise BrokerError("INVALID_ORDER_AMOUNT")
    return value


def quote(broker, route, symbol, side, quantity, budget_thb, price, market, position, env):
    if broker not in SYMBOLS or route not in ("paper", "sandbox", "live"):
        raise BrokerError("INVALID_ROUTE")
    if (
        side not in ("BUY", "SELL")
        or not re.fullmatch(SYMBOLS[broker], symbol)
        or symbol == "THB_THB"
    ):
        raise BrokerError("INVALID_ORDER")
    if (broker == "settrade" and market not in ("equity", "tfex")) or (
        broker != "settrade" and market is not None
    ):
        raise BrokerError("INVALID_MARKET")
    if position not in ("OPEN", "CLOSE") if market == "tfex" else position is not None:
        raise BrokerError("INVALID_POSITION")
    budget = broker == "bitkub" and side == "BUY"
    if budget and (not budget_thb or quantity is not None):
        raise BrokerError("USE_BUDGET_THB")
    if not budget and budget_thb is not None:
        raise BrokerError("USE_QUANTITY")
    quantity = positive(budget_thb if budget else quantity)
    price = positive(price)
    qty = Decimal(quantity)
    if broker in ("settrade", "webull") and (qty % 1 or qty > 2147483647):
        raise BrokerError("WHOLE_UNITS_REQUIRED")
    if broker in ("settrade", "webull"):
        quantity = str(int(qty))
    currency = "USD" if broker == "webull" else "THB"
    unit = "shares"
    if broker in ("innovestx", "bitkub"):
        unit = "THB" if budget else symbol.split("_")[0]
    elif market == "tfex":
        unit, currency = "contracts", "points"
    elif broker == "mt5":
        unit, currency = "lots", "quote"
    volume_only = unit in ("lots", "contracts")
    with localcontext() as ctx:
        ctx.prec = 64
        measure = qty if budget or volume_only else qty * Decimal(price)
    binding = None
    if route != "paper":
        if route != brokers.route(broker, env):
            raise BrokerError("ROUTE_MISMATCH")
        if market and env.get("SETTRADE_MARKET", "equity") != market:
            raise BrokerError("MARKET_MISMATCH")
        binding = brokers.binding(broker, env)
    return {
        "broker": broker,
        "route": route,
        "account_ref": binding,
        "market": market,
        "symbol": symbol,
        "side": side,
        "position": position,
        "type": "LIMIT",
        "quantity": quantity,
        "unit": unit,
        "price": price,
        "price_unit": currency,
        "duration": {
            "webull": "DAY CORE",
            "settrade": "DAY",
            "bitkub": "exchange default",
            "innovestx": "GTC",
            "mt5": "pending GTC",
        }[broker],
        "limit_measure": format(measure, "f"),
        "limit_unit": unit.upper() if volume_only else currency,
    }


def preview(db, args, broker, env):
    market = args.market or ("equity" if broker == "settrade" else None)
    order = quote(
        broker,
        args.route,
        args.symbol,
        args.side,
        args.quantity,
        args.budget_thb,
        args.limit,
        market,
        args.position,
        env,
    )
    created = int(time.time())
    order["id"] = secrets.token_hex(16)
    with db:
        db.execute(
            "INSERT INTO tickets VALUES (?,?,?,'preview',?)",
            (order["id"], created, json.dumps(order), created),
        )
    return {
        "status": "preview",
        "order": order,
        "expires_at_unix": created + TTL,
        "fees_included": False,
        "sent": False,
    }


def _validate(order, ticket, env):
    # Rebuild from primitive fields. Never trust a saved total, unit, or route.
    budget = order["broker"] == "bitkub" and order["side"] == "BUY"
    fresh = quote(
        order["broker"],
        order["route"],
        order["symbol"],
        order["side"],
        None if budget else order["quantity"],
        order["quantity"] if budget else None,
        order["price"],
        order["market"],
        order["position"],
        env,
    )
    if fresh["account_ref"] != order["account_ref"]:
        raise BrokerError("ACCOUNT_CHANGED")
    if order != {**fresh, "id": ticket} or not re.fullmatch("[a-f0-9]{32}", ticket):
        raise BrokerError("INVALID_TICKET")
    if order["route"] == "paper":
        return
    if env.get("THAI_INVESTOR_ENABLE") != order["broker"] + ":" + order["route"]:
        raise BrokerError("TRADING_DISABLED")
    cap = env.get("THAI_INVESTOR_MAX_" + order["limit_unit"])
    if not cap:
        raise BrokerError("ORDER_LIMIT_REQUIRED")
    if Decimal(order["limit_measure"]) > Decimal(positive(cap)):
        raise BrokerError("ORDER_LIMIT_EXCEEDED")
    if order["broker"] == "settrade" and not env.get("SETTRADE_PIN"):
        raise BrokerError("SETTRADE_PIN_REQUIRED")


def _fresh(created):
    if not 0 <= int(time.time()) - created < TTL:
        raise BrokerError("TICKET_EXPIRED")


def submit(db, ticket, env):
    row = db.execute("SELECT created,payload,status FROM tickets WHERE id=?", (ticket,)).fetchone()
    if not row:
        raise BrokerError("TICKET_NOT_FOUND")
    created, payload, status = row
    if status != "preview":
        raise BrokerError("TICKET_USED")
    _fresh(created)
    order = json.loads(payload)
    env = dict(env)
    _validate(order, ticket, env)
    remote = order["route"] != "paper"
    if remote:
        from .approval import confirm

        if db.execute("SELECT 1 FROM tickets WHERE status IN ('sending','unknown')").fetchone():
            raise BrokerError("RECONCILE_FIRST")
        try:
            confirm(order, created + TTL)
        except BrokerError as exc:
            if exc.code == "APPROVAL_CANCELLED":
                with db:
                    db.execute(
                        "UPDATE tickets SET status='cancelled',updated=? "
                        "WHERE id=? AND status='preview'",
                        (int(time.time()), ticket),
                    )
            raise
    # Serialize competing clients. Commit before the network call so an interrupted
    # process leaves a non-replayable receipt even after a machine restart.
    with db:
        db.execute("BEGIN IMMEDIATE")
        _fresh(created)
        if (
            remote
            and db.execute("SELECT 1 FROM tickets WHERE status IN ('sending','unknown')").fetchone()
        ):
            raise BrokerError("RECONCILE_FIRST")
        changed = db.execute(
            "UPDATE tickets SET status=?,updated=? WHERE id=? AND status='preview' "
            "AND payload=? AND created=?",
            ("sending" if remote else "simulated", int(time.time()), ticket, payload, created),
        )
        if not changed.rowcount:
            raise BrokerError("TICKET_USED")
    if not remote:
        return {"status": "simulated", "order": order, "sent": False, "assumed_fill": "at_limit"}
    error = None
    try:
        if brokers.send(order, env) != "accepted":
            raise BrokerError("ORDER_OUTCOME_UNKNOWN")
        outcome = "accepted"
    except BrokerError as exc:
        error = exc
        outcome = "unknown" if exc.code == "ORDER_OUTCOME_UNKNOWN" else "blocked"
    except (Exception, KeyboardInterrupt):
        error = BrokerError("ORDER_OUTCOME_UNKNOWN")
        outcome = "unknown"
    try:
        with db:
            finished = db.execute(
                "UPDATE tickets SET status=?,updated=? WHERE id=? AND status='sending'",
                (outcome, int(time.time()), ticket),
            )
            if not finished.rowcount:
                raise BrokerError("ORDER_OUTCOME_UNKNOWN")
    except Exception:
        raise BrokerError("ORDER_OUTCOME_UNKNOWN") from None
    if error:
        raise error
    return {"status": "accepted", "ticket": ticket, "route": order["route"], "fill_verified": False}


def reconcile(db, args):
    if not args.verified_at_broker:
        raise BrokerError("BROKER_VERIFICATION_REQUIRED")
    with db:
        changed = db.execute(
            "UPDATE tickets SET status=?,updated=? WHERE id=? AND "
            "((status IN ('accepted','reported_open') AND ? != 'not_sent') "
            "OR status='unknown' OR (status='sending' AND updated<?))",
            (
                "reported_" + args.outcome,
                int(time.time()),
                args.ticket,
                args.outcome,
                int(time.time()) - TTL,
            ),
        )
        if not changed.rowcount:
            raise BrokerError("NOT_RECONCILABLE")
    return {"status": "reported_" + args.outcome, "source": "user", "ticket": args.ticket}


def journal(db):
    rows = db.execute(
        "SELECT created,payload,status,updated FROM tickets "
        "ORDER BY status IN ('sending','unknown') DESC, rowid DESC LIMIT 50"
    )
    entries = []
    for created, payload, status, updated in rows:
        if status == "preview" and int(time.time()) >= created + TTL:
            status = "expired"
        entries.append(
            {
                "status": status,
                "order": json.loads(payload),
                "created_unix": created,
                "updated_unix": updated,
            }
        )
    return {"status": "ready", "orders": entries}
