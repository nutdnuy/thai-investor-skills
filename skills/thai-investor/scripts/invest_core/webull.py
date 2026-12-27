"""Webull Thailand via the pinned CLI. Cloud MCP stays read-only."""

from argparse import Namespace
from collections.abc import Mapping
from decimal import Decimal
import json
import re
import subprocess

from review_core import webull_bridge, webull_th
from review_core.csv_input import InputError

from .broker_common import BrokerError
from .brokers import ALIAS, binding


def webull(env: Mapping[str, str], details=False, check_only=False) -> dict:
    """Reuse the cash-only portfolio reader after one-read consent in the caller."""
    args = Namespace(
        operation="live",
        confirm_read=True,
        account=binding("webull", env) if ALIAS in env else None,
        details=details,
        check_only=check_only,
        local_report=None,
        usd_thb=None,
    )
    try:
        return webull_th.run(args)
    except InputError as exc:
        raise BrokerError(exc.code) from None


def _order_args(order):
    # https://developer.webull.co.th/apis/docs/trade-api/stock/
    symbol = order.get("symbol")
    quantity = order.get("quantity")
    price = order.get("price")
    client_id = order.get("id")
    if (
        not isinstance(symbol, str)
        or not webull_th.SYMBOL.fullmatch(symbol)
        or order.get("side") not in ("BUY", "SELL")
        or not isinstance(quantity, str)
        or not re.fullmatch(r"[1-9][0-9]{0,15}", quantity)
        or not isinstance(price, str)
        or not webull_th.NUMBER.fullmatch(price)
        or Decimal(price) <= 0
        or not isinstance(client_id, str)
        or not re.fullmatch(r"[0-9a-f]{32}", client_id)
    ):
        raise BrokerError("INVALID_ORDER")
    return [
        "--symbol",
        symbol,
        "--side",
        order["side"],
        "--qty",
        quantity,
        "--type",
        "LIMIT",
        "--limit-price",
        price,
        "--market",
        "US",
        "--session",
        "CORE",
        "--time-in-force",
        "DAY",
        "--entrust-type",
        "QTY",
        "--client-order-id",
        client_id,
    ]


def webull_order(env: Mapping[str, str], order: Mapping[str, str]) -> str:
    """Submit a previously confirmed US equity order. Require a specific cash alias."""
    alias = binding("webull", env)
    flags = _order_args(order)
    try:
        accounts = webull_bridge.Webull()._index()
        if alias not in accounts:
            raise BrokerError("WEBULL_UNKNOWN_ACCOUNT")
        account_id, cash = accounts[alias]
        if not cash:
            raise BrokerError("WEBULL_CASH_ONLY")
        exe = webull_bridge._preflight()
    except InputError as exc:
        raise BrokerError(exc.code) from None

    # The CLI emits raw JSON on HTTP 200. Errors on stderr may contain private data.
    # Never retry a failed invocation. Confirm the echoed client ID and Webull's ID.
    try:
        result = subprocess.run(
            [str(exe), "order", "stock", "submit", "--account-id", account_id, *flags, "--yes"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=exe.parent,
            env=webull_bridge._environment(),
            shell=False,
            timeout=40,
            check=False,
        )
        if result.returncode == 0 and len(result.stdout) <= 65536:
            reply = json.loads(result.stdout, object_pairs_hook=webull_bridge._fields)
            if (
                isinstance(reply, dict)
                and "error" not in reply
                and "error_code" not in reply
                and reply.get("client_order_id") == order["id"]
                and isinstance(reply.get("order_id"), str)
                and webull_bridge.IDENTIFIER.fullmatch(reply["order_id"])
            ):
                return "accepted"
    except (OSError, subprocess.SubprocessError, ValueError, RecursionError, KeyboardInterrupt):
        pass
    raise BrokerError("ORDER_OUTCOME_UNKNOWN")
