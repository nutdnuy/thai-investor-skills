"""MetaTrader 5 terminal access. Never log in or switch the terminal's account."""

from collections.abc import Mapping
from contextlib import contextmanager, suppress
from decimal import Decimal
import re

from .broker_common import BrokerError, amount


_SYMBOL = re.compile(r"[a-zA-Z0-9#._+/-]{1,64}")


@contextmanager
def _terminal(env, *, trading=False):
    login = env.get("MT5_LOGIN", "")
    server = env.get("MT5_SERVER", "")
    mode = env.get("MT5_MODE", "demo")
    if (
        not re.fullmatch(r"[1-9][0-9]{0,19}", login)
        or not server.strip()
        or not server.isprintable()
        or mode not in ("demo", "real")
    ):
        raise BrokerError("MT5_CONFIG")
    try:
        import MetaTrader5 as sdk
    except (ImportError, OSError):
        raise BrokerError("MT5_SDK_REQUIRED") from None

    def verify():
        terminal = sdk.terminal_info()
        if terminal is None or terminal.connected is not True:
            raise BrokerError("MT5_DISCONNECTED")
        account = sdk.account_info()
        expected = sdk.ACCOUNT_TRADE_MODE_DEMO if mode == "demo" else sdk.ACCOUNT_TRADE_MODE_REAL
        if (
            account is None
            or type(account.login) is not int
            or account.login != int(login)
            or account.server != server
            or type(account.trade_mode) is not int
            or account.trade_mode != expected
        ):
            raise BrokerError("MT5_ACCOUNT_MISMATCH")
        if trading and (
            terminal.trade_allowed is not True
            or terminal.tradeapi_disabled is not False
            or account.trade_allowed is not True
            or account.trade_expert is not True
        ):
            raise BrokerError("MT5_TRADE_DISABLED")
        return account

    try:
        if sdk.initialize(timeout=10_000) is not True:
            raise BrokerError("MT5_DISCONNECTED")
        verify()
        yield sdk, verify
    except BrokerError:
        raise
    except Exception:
        # The native SDK's messages can include the terminal path or account information.
        raise BrokerError("MT5_UNAVAILABLE") from None
    finally:
        # Preserve an order's known (or uncertain) outcome even if teardown fails.
        with suppress(Exception):
            sdk.shutdown()


def mt5(env: Mapping[str, str]) -> list[dict]:
    """Deposit-currency balance and open lots. Neither P&L nor notional is cash."""
    with _terminal(env) as (sdk, verify):
        positions = sdk.positions_get()
        account = verify()  # Discard the result if the terminal switched accounts.
        if not isinstance(positions, tuple) or not re.fullmatch(
            "[A-Za-z0-9]{2,12}", account.currency
        ):
            raise BrokerError("MT5_INVALID_RESPONSE")
        balance = amount(account.balance)
        rows = [
            {
                "kind": "cash",
                "symbol": account.currency,
                "quantity": balance,
                "currency": account.currency,
                "value": balance,
            }
        ]
        sides = {sdk.POSITION_TYPE_BUY: "long", sdk.POSITION_TYPE_SELL: "short"}
        for pos in positions:
            quantity = amount(pos.volume)
            if (
                type(pos.type) is not int
                or pos.type not in sides
                or Decimal(quantity) <= 0
                or not _SYMBOL.fullmatch(pos.symbol)
            ):
                raise BrokerError("MT5_INVALID_RESPONSE")
            rows.append({"kind": sides[pos.type], "symbol": pos.symbol, "quantity": quantity})
        return rows


def _pending_request(sdk, order):
    symbol, side = order["symbol"], order["side"]
    if not _SYMBOL.fullmatch(symbol) or side not in ("BUY", "SELL"):
        raise BrokerError("ORDER_REJECTED")
    info = sdk.symbol_info(symbol)
    volume = Decimal(amount(order["quantity"]))
    price = Decimal(amount(order["price"]))
    # Never silently round a confirmed value to fit a tick, lot step or SDK double.
    if info is None or info.name != symbol:
        raise BrokerError("ORDER_REJECTED")
    step = Decimal(amount(info.volume_step))
    tick = Decimal(amount(info.trade_tick_size))
    if (
        volume <= 0
        or price <= 0
        or not Decimal(amount(info.volume_min)) <= volume <= Decimal(amount(info.volume_max))
        or step <= 0
        or tick <= 0
        or volume % step
        or price % tick
        or any(Decimal(str(float(x))) != x for x in (volume, price))
    ):
        raise BrokerError("ORDER_REJECTED")
    return {
        "action": sdk.TRADE_ACTION_PENDING,
        "type": sdk.ORDER_TYPE_BUY_LIMIT if side == "BUY" else sdk.ORDER_TYPE_SELL_LIMIT,
        "symbol": symbol,
        "volume": float(volume),
        "price": float(price),
        "type_time": sdk.ORDER_TIME_GTC,
        "type_filling": sdk.ORDER_FILLING_RETURN,
    }


def mt5_order(env: Mapping[str, str], order: Mapping[str, str]) -> str:
    """Submit one previously confirmed GTC limit order. Acceptance is not a fill."""
    with _terminal(env, trading=True) as (sdk, verify):
        request = _pending_request(sdk, order)
        check = sdk.order_check(request)
        if check is None or type(check.retcode) is not int or check.retcode != 0:
            raise BrokerError("ORDER_REJECTED")
        verify()
        try:
            result = sdk.order_send(request)
            code = result.retcode
            if type(code) is int and code in (sdk.TRADE_RETCODE_PLACED, sdk.TRADE_RETCODE_DONE):
                if type(result.order) is int and result.order > 0:
                    return "accepted"
            # Only definite rejections. Timeouts, disconnections and partial fills
            # all require checking the terminal before considering another order.
            rejected = type(code) is int and code in (
                sdk.TRADE_RETCODE_REJECT,
                sdk.TRADE_RETCODE_CANCEL,
                sdk.TRADE_RETCODE_INVALID,
                sdk.TRADE_RETCODE_INVALID_VOLUME,
                sdk.TRADE_RETCODE_INVALID_PRICE,
                sdk.TRADE_RETCODE_INVALID_STOPS,
                sdk.TRADE_RETCODE_TRADE_DISABLED,
                sdk.TRADE_RETCODE_MARKET_CLOSED,
                sdk.TRADE_RETCODE_NO_MONEY,
                sdk.TRADE_RETCODE_INVALID_EXPIRATION,
                sdk.TRADE_RETCODE_SERVER_DISABLES_AT,
                sdk.TRADE_RETCODE_CLIENT_DISABLES_AT,
                sdk.TRADE_RETCODE_INVALID_FILL,
                sdk.TRADE_RETCODE_LIMIT_ORDERS,
                sdk.TRADE_RETCODE_LIMIT_VOLUME,
                sdk.TRADE_RETCODE_INVALID_ORDER,
            )
        except (Exception, KeyboardInterrupt):
            raise BrokerError("ORDER_OUTCOME_UNKNOWN") from None
        raise BrokerError("ORDER_REJECTED" if rejected else "ORDER_OUTCOME_UNKNOWN")
