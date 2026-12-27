"""Settrade Investor SDK 2.3.0. One isolated login per approved operation."""

from collections.abc import Mapping
from contextlib import redirect_stderr, redirect_stdout
from decimal import Decimal
import json
import logging
import multiprocessing
import os
from pathlib import Path
import re
import tempfile

from .broker_common import BrokerError, amount


_SYMBOL = re.compile(r"[A-Za-z0-9][A-Za-z0-9.&_+-]{0,31}")


def _config(env):
    auth = {
        "app_id": env.get("SETTRADE_APP_ID", ""),
        "app_secret": env.get("SETTRADE_APP_SECRET", ""),
        "app_code": env.get("SETTRADE_APP_CODE", ""),
        "broker_id": env.get("SETTRADE_BROKER_ID", "SANDBOX"),
    }
    account = env.get("SETTRADE_ACCOUNT_NO", "")
    market = env.get("SETTRADE_MARKET", "equity")
    sandbox = auth["broker_id"] == "SANDBOX"
    if (
        not all(value.strip() for value in auth.values())
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", account)
        or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", auth["app_code"])
        or (not sandbox and not re.fullmatch(r"[0-9]{3}", auth["broker_id"]))
        or sandbox != (auth["app_code"].upper() == "SANDBOX")
        or market not in ("equity", "tfex")
    ):
        raise BrokerError("SETTRADE_CONFIG")
    return auth, account, market == "tfex"


def _value(item):
    return amount(item.get("value") if isinstance(item, dict) else item)


def _snapshot(api, account, tfex):
    info = api.get_account_info()
    data = api.get_portfolios()
    positions = data.get("portfolioList") if isinstance(data, dict) else data
    if not isinstance(info, dict) or not isinstance(positions, list):
        raise BrokerError("INVALID_RESPONSE")
    # Margin credit, buying power and futures notional are never cash.
    field = "actualCashBalance" if info.get("accountType") == "CREDIT_BALANCE" else "cashBalance"
    cash = _value(info.get(field))
    rows = [{"kind": "cash", "symbol": "THB", "quantity": cash, "value": cash, "currency": "THB"}]
    fields = (
        (("long", "actualLongPosition"), ("short", "actualShortPosition"))
        if tfex
        else (("asset", "actualVolume"),)
    )
    for item in positions:
        if not isinstance(item, dict) or item.get("accountNo", account) != account:
            raise BrokerError("INVALID_RESPONSE")
        symbol = item.get("symbol")
        if not isinstance(symbol, str) or not _SYMBOL.fullmatch(symbol):
            raise BrokerError("INVALID_RESPONSE")
        for kind, key in fields:
            quantity = amount(item.get(key))
            count = Decimal(quantity)
            if count < 0 or count != count.to_integral_value():
                raise BrokerError("INVALID_RESPONSE")
            if not count:
                continue
            row = {"kind": kind, "quantity": quantity, "symbol": symbol}
            if not tfex and not item.get("showNA") and item.get("marketValue") is not None:
                row.update(value=_value(item["marketValue"]), currency="THB")
            rows.append(row)
    return rows


def _limit(env, order, tfex):
    pin, side = env.get("SETTRADE_PIN", ""), order.get("side")
    symbol, position = order.get("symbol", ""), order.get("position")
    qty, price = (Decimal(amount(order.get(k))) for k in ("quantity", "price"))
    if (
        not re.fullmatch(r"[0-9]{1,32}", pin)
        or side not in ("BUY", "SELL")
        or not _SYMBOL.fullmatch(symbol)
        or not 0 < qty <= 2_147_483_647
        or qty % 1
        or price <= 0
        or Decimal(str(float(price))) != price
        or (position not in ("OPEN", "CLOSE") if tfex else position is not None)
    ):
        raise BrokerError("ORDER_REJECTED")
    params = dict(
        pin=pin,
        symbol=symbol,
        price=float(price),
        volume=int(qty),
        price_type="Limit",
        validity_type="Day",
        bypass_warning=False,
    )
    if tfex:
        params.update(side="Long" if side == "BUY" else "Short", position=position.title())
    else:
        params.update(side=side.title(), trustee_id_type="Local")
    return params


def _submit(api, account, tfex, params):
    try:
        reply = api.place_order(**params)
        reject = str(reply.get("rejectCode", ""))
        if reject.isdigit() and int(reject) != 0:
            raise BrokerError("ORDER_REJECTED")
        number = reply.get("orderNo")
        valid_number = (
            type(number) is int
            and number > 0
            or isinstance(number, str)
            and re.fullmatch(r"[0-9A-Za-z][0-9A-Za-z-]{0,63}", number)
            and number.strip("0")
        )
        expected = {
            "accountNo": account,
            "symbol": params["symbol"],
            "side": params["side"],
            "priceType": "Limit",
            "validity": "Day",
            "qty" if tfex else "vol": params["volume"],
        }
        if tfex:
            expected["position"] = params["position"]
        if (
            reject == "0"
            and not reply.get("rejectReason")
            and valid_number
            and reply["status"] in ("O", "M", "P", "Q", "A", "F")
            and type(reply["qty" if tfex else "vol"]) is int
            and all(reply.get(k) == v for k, v in expected.items())
            and Decimal(_value(reply["price"])) == Decimal(str(params["price"]))
        ):
            return "accepted"
    except BrokerError as exc:
        if exc.code == "ORDER_REJECTED":
            raise
    except Exception as exc:
        if getattr(exc, "status_code", None) in (400, 401, 403, 422):
            raise BrokerError("ORDER_REJECTED") from None
    raise BrokerError("ORDER_OUTCOME_UNKNOWN")


def _call(investor, auth, account, tfex, params):
    client = investor(**auth, is_auto_queue=False)
    api = (client.Derivatives if tfex else client.Equity)(account_no=account)
    if params is None:
        return _snapshot(api, account, tfex)
    return _submit(api, account, tfex, params)


def _worker(pipe, home, args):
    # This SDK creates config and log files on import. Never use the caller's profile.
    system = {k: os.environ[k] for k in ("SYSTEMROOT", "WINDIR") if k in os.environ}
    os.environ.clear()
    os.environ.update(system, HOME=home, USERPROFILE=home, PATH=os.defpath)
    logging.disable(logging.CRITICAL)
    with pipe, redirect_stdout(None), redirect_stderr(None):
        try:
            import settrade_v2 as sdk

            if sdk.__version__ != "2.3.0":
                raise BrokerError("SETTRADE_SDK_REQUIRED")
            request = sdk.context.request

            def once(**kw):
                response = request(**kw, timeout=10, allow_redirects=False)
                if 300 <= response.status_code < 400:
                    raise ValueError("Unexpected redirect")
                return response

            sdk.context.request = once
            result = _call(sdk.Investor, *args)
            message = {"ok": result}
        except ImportError:
            message = {"error": "SETTRADE_SDK_REQUIRED"}
        except BrokerError as exc:
            message = {"error": exc.code}
        except Exception:
            message = {"error": "SETTRADE_UNAVAILABLE"}
        pipe.send_bytes(json.dumps(message).encode())


def _run(auth, account, tfex, params):
    ctx = multiprocessing.get_context("spawn")
    failure = "ORDER_OUTCOME_UNKNOWN" if params is not None else "SETTRADE_UNAVAILABLE"
    try:
        with tempfile.TemporaryDirectory() as home:
            (Path(home) / "AppData").mkdir()
            reader, writer = ctx.Pipe(duplex=False)
            with reader, writer:
                args = (auth, account, tfex, params)
                proc = ctx.Process(target=_worker, args=(writer, home, args))
                proc.start()
                writer.close()
                try:
                    if not reader.poll(40):
                        raise BrokerError(failure)
                    result = json.loads(reader.recv_bytes(2_000_000))
                    proc.join(timeout=1)
                finally:
                    if proc.is_alive():
                        proc.kill()
                    proc.join()
                    proc.close()
    except (OSError, EOFError, ValueError, RuntimeError, KeyboardInterrupt):
        raise BrokerError(failure) from None
    if "error" in result:
        raise BrokerError(result["error"])
    return result["ok"]


def settrade(env: Mapping[str, str]) -> list[dict]:
    """Read cash and positions for one selected equity or derivatives account."""
    return _run(*_config(env), None)


def settrade_order(env: Mapping[str, str], order: Mapping[str, str]) -> str:
    """Send a single confirmed day limit order with all warnings enabled."""
    auth, account, tfex = _config(env)
    return _run(auth, account, tfex, _limit(env, order, tfex))
