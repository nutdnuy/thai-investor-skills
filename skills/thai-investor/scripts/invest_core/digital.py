"""Bitkub and InnovestX Digital Assets. Only balances and explicit THB limit orders.

Contracts: https://github.com/bitkub/bitkub-official-api-docs (REST v3 and v4)
           https://api-docs.innovestxonline.com/
"""

from collections.abc import Mapping
from decimal import Decimal
import hmac
from http.client import HTTPException, HTTPSConnection
import json
import re
import time
import uuid

from .broker_common import BrokerError, amount


_BITKUB = "api.bitkub.com"
_INVX = "api.innovestxonline.com"
_JSON = "application/json"
_MAX_RESPONSE = 1_048_576
_UNKNOWN = "ORDER_OUTCOME_UNKNOWN"


def _credentials(env, provider):
    key = env.get(provider + "_API_KEY")
    secret = env.get(provider + "_API_SECRET")
    if not key or not secret:
        raise BrokerError("MISSING_CREDENTIALS")
    if not all(isinstance(x, str) and re.fullmatch(r"[!-~]{1,512}", x) for x in (key, secret)):
        raise BrokerError("INVALID_CREDENTIALS")
    return key, secret


def _unique_fields(pairs):
    fields = dict(pairs)
    if len(fields) != len(pairs):
        raise ValueError
    return fields


def _request(host, method, path, headers, body=b""):
    # Direct TLS only. Never follow a redirect with signed headers or replay a POST.
    sending = method == "POST"
    try:
        connection = HTTPSConnection(host, timeout=10)
        try:
            connection.request(method, path, headers=headers, body=body or None)
            response = connection.getresponse()
            if response.status in (400, 401, 403):
                raise BrokerError("ORDER_REJECTED" if sending else "READ_REJECTED")
            if response.status != 200:
                raise BrokerError(_UNKNOWN if sending else "PROVIDER_UNAVAILABLE")
            raw = response.read(_MAX_RESPONSE + 1)
            if len(raw) > _MAX_RESPONSE:
                raise ValueError
            return json.loads(raw, object_pairs_hook=_unique_fields, parse_float=Decimal)
        finally:
            connection.close()
    except (HTTPException, OSError, KeyboardInterrupt):
        raise BrokerError(_UNKNOWN if sending else "PROVIDER_UNAVAILABLE") from None
    except (ValueError, ArithmeticError, RecursionError):
        raise BrokerError(_UNKNOWN if sending else "INVALID_RESPONSE") from None


def _bitkub(env, path, body=b""):
    key, secret = _credentials(env, "BITKUB")
    clock = _request(_BITKUB, "GET", "/api/v3/servertime", {})
    if type(clock) is not int or not 10**12 <= clock < 10**13:
        raise BrokerError("INVALID_RESPONSE")
    method = "POST" if body else "GET"
    payload = f"{clock}{method}{path}".encode() + body
    headers = {
        "Accept": _JSON,
        "Content-Type": _JSON,
        "X-BTK-APIKEY": key,
        "X-BTK-TIMESTAMP": str(clock),
        "X-BTK-SIGN": hmac.digest(secret.encode(), payload, "sha256").hex(),
    }
    return _request(_BITKUB, method, path, headers, body)


def _innovestx(env, path, body=b""):
    key, secret = _credentials(env, "INNOVESTX")
    uid = str(uuid.uuid4())
    now = str(time.time_ns() // 1_000_000)
    method = "POST" if body else "GET"
    payload = f"{key}{method}{_INVX}{path}{_JSON}{uid}{now}".encode() + body
    headers = {
        "Content-Type": _JSON,
        "X-INVX-APIKEY": key,
        "X-INVX-REQUEST-UID": uid,
        "X-INVX-TIMESTAMP": now,
        "X-INVX-SIGNATURE": hmac.digest(secret.encode(), payload, "sha256").hex(),
    }
    return _request(_INVX, method, path, headers, body)


def _balances(reply, success_code, symbol_field, quantity_field):
    if not isinstance(reply, dict) or reply.get("code") != success_code:
        raise BrokerError("READ_REJECTED")
    if not isinstance(reply.get("data"), list):
        raise BrokerError("INVALID_RESPONSE")
    rows = []
    seen = set()
    for item in reply["data"]:
        if not isinstance(item, dict):
            raise BrokerError("INVALID_RESPONSE")
        symbol = item.get(symbol_field)
        if (
            not isinstance(symbol, str)
            or not re.fullmatch(r"[A-Z0-9]{1,20}", symbol)
            or symbol in seen
        ):
            raise BrokerError("INVALID_RESPONSE")
        seen.add(symbol)
        quantity = amount(item.get(quantity_field))
        numeric = Decimal(quantity)
        if numeric < 0:
            raise BrokerError("INVALID_RESPONSE")
        if numeric:
            kind = "cash" if symbol == "THB" else "asset"
            rows.append({"symbol": symbol, "quantity": quantity, "kind": kind})
    return rows


def bitkub(env: Mapping[str, str]) -> list[dict]:
    return _balances(_bitkub(env, "/api/v4/wallet/balances"), "0", "currency", "total")


def innovestx(env: Mapping[str, str]) -> list[dict]:
    reply = _innovestx(env, "/api/v1/digital-asset/account/balance/inquiry")
    return _balances(reply, "0000", "product", "amount")


def _number(text):
    # Keep decimal JSON numbers exact. Bitkub rejects trailing fractional zeros.
    if not isinstance(text, str) or not re.fullmatch(
        r"(?:0|[1-9][0-9]{0,23})(?:\.[0-9]{1,18})?", text
    ):
        raise BrokerError("INVALID_ORDER")
    if Decimal(text) <= 0:
        raise BrokerError("INVALID_ORDER")
    return text.rstrip("0").rstrip(".") if "." in text else text


def _limit(order):
    symbol = order.get("symbol")
    side = order.get("side")
    if not isinstance(symbol, str) or not re.fullmatch(r"[A-Z0-9]{1,20}_THB", symbol):
        raise BrokerError("INVALID_ORDER")
    if side not in ("BUY", "SELL") or symbol == "THB_THB":
        raise BrokerError("INVALID_ORDER")
    return symbol, side, _number(order.get("quantity")), _number(order.get("price"))


def _accepted(data, field):
    if not isinstance(data, dict) or not re.fullmatch(r"[1-9][0-9]{0,31}", str(data.get(field))):
        raise BrokerError(_UNKNOWN)
    return "accepted"


def bitkub_order(env: Mapping[str, str], order: dict) -> str:
    """BUY spends a THB budget. SELL specifies a quantity of the base asset."""
    symbol, side, quantity, price = _limit(order)
    action = "place-bid" if side == "BUY" else "place-ask"
    body = f'{{"sym":"{symbol.lower()}","amt":{quantity},"rat":{price},"typ":"limit"}}'.encode()
    reply = _bitkub(env, "/api/v3/market/" + action, body)
    if not isinstance(reply, dict) or type(reply.get("error")) is not int:
        raise BrokerError(_UNKNOWN)
    code = reply["error"]
    if code in {*range(1, 10), *range(11, 16), 17, 18, 22, 24, 25, 30, 52, 55, 56, 57, 61}:
        raise BrokerError("ORDER_REJECTED")
    if code != 0:
        raise BrokerError(_UNKNOWN)
    return _accepted(reply.get("result"), "id")


def innovestx_order(env: Mapping[str, str], order: dict) -> str:
    """Both sides use base asset units. Time in force is GTC."""
    symbol, side, quantity, price = _limit(order)
    pair = symbol.replace("_", "")
    side_code = 0 if side == "BUY" else 1
    body = (
        f'{{"symbol":"{pair}","timeInForce":1,"side":{side_code},'
        f'"quantity":{quantity},"orderType":2,"limitPrice":{price}}}'
    ).encode()
    reply = _innovestx(env, "/api/v1/digital-asset/order/send", body)
    if not isinstance(reply, dict):
        raise BrokerError(_UNKNOWN)
    code = reply.get("code")
    if code in ("4001", "4002", "4003", "4004", "4005", "4007", "4008", "4010", "4011", "4012"):
        raise BrokerError("ORDER_REJECTED")
    if code != "0000":
        raise BrokerError(_UNKNOWN)
    return _accepted(reply.get("data"), "orderId")
