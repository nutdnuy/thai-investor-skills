"""Value a single Webull Thailand cash account, entirely in memory."""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal
import re

from .csv_input import BANGKOK, InputError
from .valuation import ZERO, money
from .webull_bridge import Webull, status

NUMBER = re.compile(r"(?:[0-9]{1,16})(?:\.[0-9]{1,16})?")
SYMBOL = re.compile(r"[A-Z0-9][A-Z0-9.-]{0,24}")
TYPES = {"EQUITY", "STOCK", "ETF", "US_STOCK", "US_ETF"}


def _number(value, positive=False):
    if not isinstance(value, (str, int, Decimal)) or not NUMBER.fullmatch(str(value)):
        raise InputError("WEBULL_NUMERIC_INPUT")
    n = Decimal(value)
    if positive and not n:
        raise InputError("WEBULL_NUMERIC_INPUT")
    return n


def _percent(n, total):
    return money(n * 100 / total) if total else None


def _books(balance, positions):
    if not isinstance(balance, dict) or not isinstance(positions, list):
        raise InputError("WEBULL_INCOMPLETE")
    if any(
        balance.get(key)
        for key in ("next_cursor", "has_next", "has_more", "next_page", "pagination_key")
    ):
        raise InputError("WEBULL_INCOMPLETE")
    assets = balance.get("account_currency_assets")
    if not isinstance(assets, list) or not assets:
        raise InputError("WEBULL_INCOMPLETE")
    funds = {}
    seen = set()
    for line in assets:
        if not isinstance(line, dict):
            raise InputError("WEBULL_INCOMPLETE")
        currency = line.get("currency")
        if (
            not isinstance(currency, str)
            or not re.fullmatch(r"[A-Z]{3}", currency)
            or currency in seen
        ):
            raise InputError("WEBULL_CURRENCY")
        seen.add(currency)
        pair = (_number(line.get("cash_balance")), _number(line.get("market_value")))
        if currency not in ("USD", "THB"):
            if any(pair):
                raise InputError("WEBULL_CURRENCY")
            continue
        funds[currency] = pair
    if not funds:
        raise InputError("WEBULL_CURRENCY")
    values = defaultdict(dict)
    for position in positions:
        if not isinstance(position, dict) or position.get("legs"):
            raise InputError("WEBULL_PRODUCT")
        kind = position.get("instrument_type")
        currency = position.get("currency")
        if (
            not isinstance(kind, str)
            or kind not in TYPES
            or currency != "USD"
            or currency not in funds
        ):
            raise InputError("WEBULL_PRODUCT")
        symbol = position.get("symbol")
        if (
            not isinstance(symbol, str)
            or not SYMBOL.fullmatch(symbol)
            or symbol in values[currency]
        ):
            raise InputError("WEBULL_INSTRUMENT")
        if position.get("side") in ("SHORT", "SELL") or position.get("position_side") == "SHORT":
            raise InputError("WEBULL_PRODUCT")
        qty = _number(position.get("quantity"), positive=True)
        price = _number(position.get("last_price"), positive=True)
        values[currency][symbol] = (qty, price, qty * price)
    return funds, values


def analyze(balance, positions, *, rate=None, details=False):
    """Use per-currency cash and positions. Buying power and account totals are not line items."""
    try:
        funds, holdings = _books(balance, positions)
    except InputError as err:
        return {"status": "partial", "total": None, "warnings": [err.code]}
    native = {}
    instruments = []
    thb_total = ZERO
    reported = {}
    mismatch = False
    for ccy, (cash, control) in sorted(funds.items()):
        group = holdings[ccy]
        computed = sum((n[2] for n in group.values()), ZERO)
        # Allow cent-level rounding per instrument. A larger difference may
        # indicate stale prices, an unsupported leg, or a partial response.
        reported[ccy] = {
            "cash": money(cash),
            "securities": money(control),
            "price_difference": money(computed - control),
            "securities_share_pct": _percent(control, control + cash),
        }
        if abs(computed - control) > Decimal("0.01") * len(group):
            mismatch = True
        total = cash + computed
        largest = max((n[2] for n in group.values()), default=ZERO)
        native[ccy] = {
            "cash": money(cash),
            "securities": money(computed),
            "total": money(total),
            "cash_pct": _percent(cash, total),
            "securities_pct": _percent(computed, total),
            "largest_position_pct": _percent(largest, total) if group else None,
            "positions": len(group),
        }
        if details:
            for symbol, (qty, price, value) in sorted(group.items(), key=lambda item: -item[1][2]):
                instruments.append(
                    {
                        "symbol": symbol,
                        "currency": ccy,
                        "quantity": str(qty),
                        "last_price": str(price),
                        "value": money(value),
                        "weight_pct_in_currency": _percent(value, total),
                    }
                )
        if thb_total is not None:
            if ccy == "THB":
                thb_total += total
            elif rate is not None:
                thb_total += total * rate
            elif total:
                thb_total = None
    if mismatch:
        return {
            "status": "partial",
            "total": None,
            "warnings": ["WEBULL_MARKET_MISMATCH"],
            "broker_values": reported,
        }
    result = {
        "status": "complete",
        "native": native,
        "total": money(thb_total),
        "total_currency": "THB",
        "rate_source": "user" if rate else None,
        "usd_thb": str(rate) if rate else None,
        "warnings": [],
    }
    if details:
        result["instruments"] = instruments
    return result


def _example():
    return (
        {
            "account_currency_assets": [
                {
                    "currency": "USD",
                    "cash_balance": "500.00",
                    "market_value": "2500",
                    "buying_power": "4000",
                }
            ]
        },
        [
            {
                "symbol": "US-DEMO",
                "currency": "USD",
                "quantity": "10",
                "last_price": "150",
                "instrument_type": "EQUITY",
            },
            {
                "symbol": "SAMPLE-ETF",
                "currency": "USD",
                "quantity": "5",
                "last_price": "200",
                "instrument_type": "ETF",
            },
        ],
    )


def register(subcommands):
    command = subcommands.add_parser(
        "webull", allow_abbrev=False, help="Read a Webull Thailand cash account"
    )
    modes = command.add_subparsers(dest="operation", required=True)
    for op in ("status", "accounts", "demo", "live", "cloud"):
        p = modes.add_parser(op, allow_abbrev=False)
        if op in ("accounts", "live", "cloud"):
            p.add_argument(
                "--confirm-read", action="store_true", help="Authorize one read from Webull TH"
            )
        out = p.add_mutually_exclusive_group()
        out.add_argument("--json", action="store_true")
        if op in ("demo", "live", "cloud"):
            out.add_argument("--local-report", metavar="NEW.md")
            p.add_argument(
                "--usd-thb",
                metavar="RATE",
                help="User supplied THB per USD for an indicative total",
            )
            visibility = p.add_mutually_exclusive_group()
            visibility.add_argument(
                "--details", action="store_true", help="Include instruments in the result"
            )
            visibility.add_argument(
                "--check-only", action="store_true", help="Suppress all monetary and position data"
            )
        if op == "live":
            p.add_argument(
                "--account", metavar="ALIAS", help="An alias from accounts, never a raw account ID"
            )


def run(args):
    op = args.operation
    if op == "status":
        return status()
    if op in ("accounts", "live", "cloud") and not args.confirm_read:
        raise InputError("WEBULL_CONSENT_REQUIRED")
    if op == "accounts":
        return {"mode": "webull_accounts", "accounts": Webull().accounts(), "status": "complete"}
    if args.check_only and args.local_report:
        raise InputError("INVALID_ARGUMENTS")
    rate = _number(args.usd_thb, positive=True) if args.usd_thb is not None else None
    if op == "demo":
        balance, positions = _example()
        received = None
    else:
        if op == "cloud":
            from .webull_cloud import Cloud

            balance, positions = Cloud().fetch()
        else:
            balance, positions = Webull().fetch(args.account)
        received = datetime.now(BANGKOK).isoformat(timespec="seconds")
    data = analyze(balance, positions, rate=rate, details=args.details)
    result = {
        "mode": "webull_" + op,
        "status": data["status"],
        "region": "th",
        "warnings": data["warnings"],
        "received_at": received,
    }
    if args.check_only:
        result["allocation_computed"] = any(
            book["cash_pct"] is not None for book in data.get("native", {}).values()
        )
        result["check_only"] = True
        return result
    result.update(data)
    return result
