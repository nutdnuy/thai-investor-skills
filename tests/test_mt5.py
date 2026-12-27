"""Fake the Windows extension and the terminal. Never look up a real account."""

import sys
from types import SimpleNamespace as Record
import unittest
from unittest.mock import Mock, patch

from invest_core.mt5 import BrokerError, mt5, mt5_order


ENV = {"MT5_LOGIN": "98765", "MT5_SERVER": "Example-Demo"}
ORDER = {"side": "BUY", "symbol": "EURUSD.m", "quantity": "0.02", "price": "1.08"}


class TerminalTests(unittest.TestCase):
    def setUp(self):
        self.sdk = sdk = Mock(
            ACCOUNT_TRADE_MODE_DEMO=0,
            ACCOUNT_TRADE_MODE_REAL=2,
            POSITION_TYPE_BUY=0,
            POSITION_TYPE_SELL=1,
            ORDER_TYPE_BUY_LIMIT=2,
            ORDER_TYPE_SELL_LIMIT=3,
            TRADE_ACTION_PENDING=5,
            ORDER_TIME_GTC=0,
            ORDER_FILLING_RETURN=2,
            TRADE_RETCODE_PLACED=10008,
            TRADE_RETCODE_DONE=10009,
            TRADE_RETCODE_REJECT=10006,
        )
        self.enterContext(patch.dict(sys.modules, MetaTrader5=sdk))
        sdk.initialize.return_value = True
        sdk.terminal_info.return_value = Record(
            connected=True, trade_allowed=True, tradeapi_disabled=False
        )
        self.account = sdk.account_info.return_value = Record(
            login=98765,
            server="Example-Demo",
            trade_mode=0,
            trade_allowed=True,
            trade_expert=True,
            currency="USD",
            balance=34.25,
            equity=52.5,
            name="secret",
        )
        sdk.positions_get.return_value = ()
        sdk.symbol_info.return_value = Record(
            name="EURUSD.m",
            volume_min=0.01,
            volume_max=5.0,
            volume_step=0.01,
            trade_tick_size=0.00001,
        )
        sdk.order_check.return_value = Record(retcode=0)
        sdk.order_send.return_value = Record(retcode=10008, order=321)

    def test_snapshot_uses_balance_and_lots_without_netting_hedged_positions(self):
        self.account.trade_allowed = False
        self.sdk.positions_get.return_value = (
            Record(symbol="EURUSD.m", volume=0.01, type=0, comment="secret"),
            Record(symbol="EURUSD.m", volume=0.02, type=1, ticket=876),
        )
        self.assertEqual(
            mt5(ENV),
            [
                {
                    "kind": "cash",
                    "symbol": "USD",
                    "quantity": "34.25",
                    "value": "34.25",
                    "currency": "USD",
                },
                {"kind": "long", "symbol": "EURUSD.m", "quantity": "0.01"},
                {"kind": "short", "symbol": "EURUSD.m", "quantity": "0.02"},
            ],
        )
        self.sdk.login.assert_not_called()
        self.sdk.order_check.assert_not_called()
        self.sdk.order_send.assert_not_called()
        self.sdk.shutdown.assert_called_once_with()

    def test_bad_config_cannot_start_terminal_or_switch_accounts(self):
        for env in (
            {},
            {"MT5_LOGIN": "1"},
            {**ENV, "MT5_MODE": "unknown"},
            {**ENV, "MT5_LOGIN": "0"},
        ):
            with self.subTest(env=env), self.assertRaises(BrokerError):
                mt5(env)
        self.sdk.initialize.assert_not_called()
        with patch.dict(sys.modules, MetaTrader5=None), self.assertRaises(BrokerError):
            mt5(ENV)

    def test_unavailable_terminal_or_mismatched_account(self):
        for field, value in (("login", 11), ("server", "other"), ("trade_mode", 2)):
            with patch.object(self.account, field, value), self.assertRaises(BrokerError):
                mt5(ENV)
        self.sdk.terminal_info.return_value.connected = False
        with self.assertRaises(BrokerError):
            mt5(ENV)
        self.sdk.initialize.return_value = False
        with self.assertRaises(BrokerError):
            mt5(ENV)
        self.sdk.positions_get.assert_not_called()
        self.sdk.shutdown.assert_called()

    def test_account_switch_discards_snapshot_and_blocks_send(self):
        for operation in (lambda: mt5(ENV), lambda: mt5_order(ENV, ORDER)):
            self.sdk.account_info.side_effect = [self.account, Record(login=87)]
            with self.assertRaises(BrokerError):
                operation()
        self.sdk.order_send.assert_not_called()

    def test_empty_is_distinct_from_failed_or_invalid_positions(self):
        self.assertEqual(len(mt5(ENV)), 1)
        for positions in (
            None,
            (Record(symbol="EURUSD", volume=1.0, type=7),),
            (Record(symbol="XXX\n", volume=1.0, type=0),),
            (Record(symbol="USDJPY", volume=float("nan"), type=0),),
        ):
            self.sdk.positions_get.return_value = positions
            with self.assertRaises(BrokerError):
                mt5(ENV)
        self.sdk.positions_get.side_effect = RuntimeError("secret")
        with self.assertRaises(BrokerError) as caught:
            mt5(ENV)
        self.assertNotIn("secret", str(caught.exception))
        self.assertEqual(self.sdk.shutdown.call_count, 6)

    def test_pending_limit_checked_before_send_once(self):
        for side, typ in (("BUY", 2), ("SELL", 3)):
            self.sdk.reset_mock()
            self.assertEqual(mt5_order(ENV, {**ORDER, "side": side}), "accepted")
            request = {
                "symbol": "EURUSD.m",
                "type": typ,
                "action": 5,
                "volume": 0.02,
                "price": 1.08,
                "type_filling": 2,
                "type_time": 0,
            }
            self.sdk.order_check.assert_called_once_with(request)
            self.sdk.order_send.assert_called_once_with(request)
            self.sdk.shutdown.assert_called_once_with()

    def test_real_trading_requires_matching_explicit_mode_and_permissions(self):
        self.account.trade_mode = 2
        env = {**ENV, "MT5_MODE": "real"}
        with self.assertRaises(BrokerError):
            mt5_order(ENV, ORDER)
        for target, field, value in (
            (self.account, "trade_expert", False),
            (self.account, "trade_allowed", False),
            (self.sdk.terminal_info.return_value, "trade_allowed", False),
            (self.sdk.terminal_info.return_value, "tradeapi_disabled", True),
        ):
            with patch.object(target, field, value), self.assertRaises(BrokerError):
                mt5_order(env, ORDER)
        self.sdk.order_send.assert_not_called()
        self.assertEqual(mt5_order(env, ORDER), "accepted")

    def test_invalid_request_or_check_failure_cannot_send(self):
        for field, value in (
            ("side", "typo"),
            ("symbol", "other"),
            ("price", "1.000001"),
            ("quantity", "6"),
            ("quantity", "0.015"),
            ("price", "0"),
        ):
            with self.subTest(field=field), self.assertRaises(BrokerError):
                mt5_order(ENV, {**ORDER, field: value})
        for check in (None, Record(retcode=10019)):
            self.sdk.order_check.return_value = check
            with self.assertRaises(BrokerError):
                mt5_order(ENV, ORDER)
        self.sdk.order_send.assert_not_called()

    def test_uncertain_or_rejected_orders_never_retried(self):
        for result in (
            None,
            Record(retcode=10012),
            Record(retcode=10008, order=0),
            TimeoutError("secret"),
            Record(retcode=10006),
        ):
            self.sdk.reset_mock()
            self.sdk.order_send.side_effect = [result]
            expected = (
                "ORDER_REJECTED"
                if getattr(result, "retcode", None) == 10006
                else "ORDER_OUTCOME_UNKNOWN"
            )
            with self.assertRaises(BrokerError) as caught:
                mt5_order(ENV, ORDER)
            self.assertEqual(caught.exception.code, expected)
            self.sdk.order_send.assert_called_once()
            self.sdk.shutdown.assert_called_once_with()
