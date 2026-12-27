"""Closed list of supported routes. Do not import vendor SDKs on startup."""

from hashlib import sha256
from importlib.metadata import PackageNotFoundError, version
from importlib.util import find_spec
import json
import re

from .broker_common import BrokerError
from .journey import now

REQUIRED = {
    "webull": (),
    "settrade": (
        "SETTRADE_APP_ID",
        "SETTRADE_APP_SECRET",
        "SETTRADE_APP_CODE",
        "SETTRADE_ACCOUNT_NO",
    ),
    "bitkub": ("BITKUB_API_KEY", "BITKUB_API_SECRET"),
    "innovestx": ("INNOVESTX_API_KEY", "INNOVESTX_API_SECRET"),
    "mt5": ("MT5_LOGIN", "MT5_SERVER"),
}
SDK = {"mt5": "MetaTrader5", "settrade": "settrade_v2"}
ALIAS = "THAI_INVESTOR_WEBULL_ALIAS"


def route(broker, env):
    if broker == "mt5":
        mode = env.get("MT5_MODE", "demo")
        if mode not in ("real", "demo"):
            raise BrokerError("MT5_CONFIG")
        return "sandbox" if mode == "demo" else "live"
    if broker == "settrade":
        if env.get("SETTRADE_MARKET", "equity") not in ("equity", "tfex"):
            raise BrokerError("SETTRADE_CONFIG")
        return "sandbox" if env.get("SETTRADE_BROKER_ID", "SANDBOX") == "SANDBOX" else "live"
    return "live"


def check(broker, env):
    missing = [name for name in REQUIRED[broker] if not env.get(name)]
    if not missing and broker == "settrade":
        from .settrade import _config

        _config(env)
    if broker in SDK and not find_spec(SDK[broker]):
        missing.append(SDK[broker])
    elif broker == "settrade":
        try:
            if version("settrade-v2") != "2.3.0":
                missing.append("settrade-v2==2.3.0")
        except PackageNotFoundError:
            missing.append("settrade-v2==2.3.0")
    if broker == "webull":
        try:
            from review_core.webull_bridge import status
            from review_core.csv_input import InputError
        except ImportError:
            missing.append("thai-portfolio-review")
        else:
            try:
                status()
            except InputError as error:
                missing.append(error.code)
    trading = []
    if broker == "webull" and not re.fullmatch(r"C-[0-9a-f]{10}", env.get(ALIAS, "")):
        trading.append(ALIAS)
    if broker == "settrade" and not env.get("SETTRADE_PIN"):
        trading.append("SETTRADE_PIN")
    label = route(broker, env)
    if env.get("THAI_INVESTOR_ENABLE") != f"{broker}:{label}":
        trading.append("THAI_INVESTOR_ENABLE")
    cap_unit = {"webull": "USD", "mt5": "LOTS"}.get(broker, "THB")
    if broker == "settrade" and env.get("SETTRADE_MARKET") == "tfex":
        cap_unit = "CONTRACTS"
    if not env.get("THAI_INVESTOR_MAX_" + cap_unit):
        trading.append("THAI_INVESTOR_MAX_" + cap_unit)
    return {
        "status": "missing" if missing else "configured",
        "broker": broker,
        "additional_for_orders": trading,
        "route": route(broker, env),
        "missing": missing,
        "network": False,
        "account_access_tested": False,
        "guide": "references/brokers.md",
    }


def binding(broker, env):
    # Only a pseudonymous digest goes into a ticket. A digital account is pinned
    # to the local key, not to a guessed account number.
    if any(not env.get(key) for key in REQUIRED[broker]):
        raise BrokerError("MISSING_CREDENTIALS")
    if broker == "settrade":
        from .settrade import _config

        _config(env)
    if broker == "webull":
        alias = env.get(ALIAS, "")
        if not re.fullmatch(r"C-[0-9a-f]{10}", alias):
            raise BrokerError("WEBULL_ALIAS_REQUIRED")
        return alias
    keys = {
        "mt5": ("MT5_LOGIN", "MT5_SERVER"),
        "settrade": (
            "SETTRADE_BROKER_ID",
            "SETTRADE_MARKET",
            "SETTRADE_ACCOUNT_NO",
            "SETTRADE_APP_ID",
            "SETTRADE_APP_CODE",
        ),
        "bitkub": ("BITKUB_API_KEY",),
        "innovestx": ("INNOVESTX_API_KEY",),
    }
    data = json.dumps([broker, *(env.get(k) for k in keys[broker])]).encode()
    return sha256(data).hexdigest()[:16]


def portfolio(broker, env, args):
    if not args.confirm_read:
        raise BrokerError("READ_CONSENT_REQUIRED")
    from .digital import bitkub, innovestx
    from .settrade import settrade
    from .mt5 import mt5

    result = {"broker": broker, "route": route(broker, env)}
    if broker == "webull":
        from .webull import webull

        return {**result, **webull(env, details=args.details, check_only=args.check_only)}
    read = {"bitkub": bitkub, "innovestx": innovestx, "mt5": mt5, "settrade": settrade}
    rows = read[broker](env)
    result.update(status="complete", received_at=now().isoformat())
    if args.check_only:
        return {**result, "check_only": True}
    result.update(
        cash=[r for r in rows if r["kind"] == "cash"],
        positions=sum(r["kind"] != "cash" for r in rows),
    )
    if args.details:
        result["holdings"] = [r for r in rows if r["kind"] != "cash"]
    if broker == "settrade":
        result["market"] = env.get("SETTRADE_MARKET", "equity")
    result["valuation"] = "native_units_only"
    return result


def send(order, env):
    from .digital import bitkub_order, innovestx_order
    from .settrade import settrade_order
    from .mt5 import mt5_order

    if order["broker"] == "webull":
        from .webull import webull_order

        return webull_order(env, order)
    dispatch = {
        "bitkub": bitkub_order,
        "innovestx": innovestx_order,
        "settrade": settrade_order,
        "mt5": mt5_order,
    }
    return dispatch[order["broker"]](env, order)
