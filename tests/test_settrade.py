"""Settrade SDK contract tests. No broker, real account or installed SDK needed."""

import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import Mock, patch

from invest_core import settrade as st
from invest_core.broker_common import BrokerError


ENV = {
    "SETTRADE_APP_ID": "fake-key",
    "SETTRADE_APP_SECRET": "fake-secret",
    "SETTRADE_APP_CODE": "SANDBOX",
    "SETTRADE_ACCOUNT_NO": "EXAMPLE-E",
    "SETTRADE_PIN": "000000",
}
ORDER = {"symbol": "ABC", "side": "BUY", "quantity": "100", "price": "12.50"}


class SettradeTests(unittest.TestCase):
    def setUp(self):
        self.investor = Mock()
        self.eq = self.investor.return_value.Equity.return_value
        self.tfex = self.investor.return_value.Derivatives.return_value
        self.eq.get_account_info.return_value = {"cashBalance": 22, "lineAvailable": 300}
        self.tfex.get_account_info.return_value = {"cashBalance": 21, "equity": 50}
        self.worker = self.enterContext(
            patch.object(st, "_run", side_effect=lambda *args: st._call(self.investor, *args))
        )

    def test_cash_and_shares_use_actual_fields_only(self):
        self.eq.get_portfolios.return_value = {
            "portfolioList": [
                {
                    "symbol": "ABC",
                    "actualVolume": 100,
                    "currentVolume": 20,
                    "marketValue": {"value": 1250, "decimalPlaces": 2},
                }
            ],
            "totalPortfolio": {"symbol": "_TOTAL"},
        }
        self.assertEqual(
            st.settrade(ENV),
            [
                {
                    "kind": "cash",
                    "symbol": "THB",
                    "quantity": "22",
                    "value": "22",
                    "currency": "THB",
                },
                {
                    "kind": "asset",
                    "symbol": "ABC",
                    "quantity": "100",
                    "currency": "THB",
                    "value": "1250",
                },
            ],
        )
        self.investor.assert_called_once_with(
            app_id="fake-key",
            app_secret="fake-secret",
            app_code="SANDBOX",
            broker_id="SANDBOX",
            is_auto_queue=False,
        )
        self.investor.return_value.Equity.assert_called_once_with(account_no="EXAMPLE-E")
        self.eq.place_order.assert_not_called()
        self.assertNotIn("000000", repr(self.worker.call_args))

    def test_tfex_keeps_long_and_short_contracts_separate_from_cash(self):
        self.tfex.get_portfolios.return_value = {
            "portfolioList": [
                {
                    "symbol": "S50Z26",
                    "actualLongPosition": 3,
                    "actualShortPosition": 4,
                    "longMarketValue": 900000,
                }
            ],
        }
        env = dict(
            ENV,
            SETTRADE_MARKET="tfex",
            SETTRADE_ACCOUNT_NO="EXAMPLE-D",
            SETTRADE_BROKER_ID="041",
            SETTRADE_APP_CODE="ALGO",
        )
        rows = st.settrade(env)
        self.assertEqual(rows[0]["quantity"], "21")
        self.assertEqual(
            rows[1:],
            [
                {"kind": "long", "symbol": "S50Z26", "quantity": "3"},
                {"kind": "short", "symbol": "S50Z26", "quantity": "4"},
            ],
        )
        self.assertEqual(self.investor.call_args.kwargs["broker_id"], "041")
        self.tfex.place_order.assert_not_called()

    def test_bad_config_or_size_never_connects(self):
        for overrides in (
            {"SETTRADE_MARKET": "other"},
            {"SETTRADE_ACCOUNT_NO": "../x"},
            {"SETTRADE_BROKER_ID": "041"},
            {"SETTRADE_APP_CODE": "ALGO"},
            {"SETTRADE_PIN": ""},
            {"SETTRADE_APP_SECRET": ""},
        ):
            with self.subTest(overrides=overrides), self.assertRaises(BrokerError):
                st.settrade_order(ENV | overrides, ORDER)
        for changes in (
            {"quantity": "1.2"},
            {"quantity": "0"},
            {"price": "0"},
            {"side": "SELL_SHORT"},
            {"price": "12.50000000000000111111"},
            {"position": "OPEN"},
            {"symbol": "../x"},
        ):
            with self.subTest(changes=changes), self.assertRaises(BrokerError):
                st.settrade_order(ENV, ORDER | changes)
        with self.assertRaises(BrokerError):
            st.settrade_order(dict(ENV, SETTRADE_MARKET="tfex"), ORDER)
        self.worker.assert_not_called()

    def test_unknown_or_malformed_portfolio_is_not_empty(self):
        for value in (
            {},
            {"portfolioList": None},
            [{"symbol": "ABC"}],
            [{"symbol": "x\nInjected", "actualVolume": 1}],
            [{"symbol": "ABC", "actualVolume": True}],
        ):
            self.eq.get_portfolios.return_value = value
            with self.subTest(value=value), self.assertRaises(BrokerError):
                st.settrade(ENV)

    def test_no_purchasing_power_or_unavailable_market_value(self):
        self.eq.get_portfolios.return_value = [
            {"symbol": "ABC", "actualVolume": 1, "marketValue": {"value": 0}, "showNA": True}
        ]
        self.assertEqual(st.settrade(ENV)[1], {"kind": "asset", "symbol": "ABC", "quantity": "1"})
        self.eq.get_account_info.return_value = {"lineAvailable": 100}
        with self.assertRaises(BrokerError):
            st.settrade(ENV)

    def test_equity_day_limit_no_warning_bypass(self):
        self.eq.place_order.return_value = {
            "orderNo": "TEST1",
            "accountNo": "EXAMPLE-E",
            "symbol": "ABC",
            "side": "Buy",
            "rejectCode": 0,
            "vol": 100,
            "price": {"value": 12.5},
            "priceType": "Limit",
            "validity": "Day",
            "status": "O",
        }
        self.assertEqual(st.settrade_order(ENV, ORDER), "accepted")
        self.eq.place_order.assert_called_once_with(
            pin="000000",
            symbol="ABC",
            side="Buy",
            volume=100,
            price=12.5,
            price_type="Limit",
            validity_type="Day",
            trustee_id_type="Local",
            bypass_warning=False,
        )

    def test_tfex_close_long_means_short_close(self):
        self.tfex.place_order.return_value = {
            "orderNo": 123,
            "accountNo": "EXAMPLE-D",
            "symbol": "ABC",
            "side": "Short",
            "position": "Close",
            "rejectCode": 0,
            "qty": 1,
            "price": 12.5,
            "priceType": "Limit",
            "validity": "Day",
            "status": "O",
        }
        env = dict(ENV, SETTRADE_MARKET="tfex", SETTRADE_ACCOUNT_NO="EXAMPLE-D")
        order = dict(ORDER, position="CLOSE", side="SELL", quantity="1")
        self.assertEqual(st.settrade_order(env, order), "accepted")
        self.tfex.place_order.assert_called_once_with(
            pin="000000",
            symbol="ABC",
            side="Short",
            position="Close",
            volume=1,
            price=12.5,
            price_type="Limit",
            validity_type="Day",
            bypass_warning=False,
        )

    def test_no_retry_or_secret_after_reject_or_ambiguous_submission(self):
        self.eq.place_order.side_effect = [{"rejectCode": 123}, {}, TimeoutError("fake-secret")]
        for code in ("ORDER_REJECTED", "ORDER_OUTCOME_UNKNOWN", "ORDER_OUTCOME_UNKNOWN"):
            with self.assertRaisesRegex(BrokerError, f"^{code}$"):
                st.settrade_order(ENV, ORDER)
        self.assertEqual(self.eq.place_order.call_count, 3)

    def test_does_not_claim_acceptance_for_bad_confirmation(self):
        base = {
            "orderNo": "TEST1",
            "accountNo": "EXAMPLE-E",
            "symbol": "ABC",
            "side": "Buy",
            "rejectCode": 0,
            "vol": 100,
            "price": {"value": 12.5},
            "priceType": "Limit",
            "validity": "Day",
            "status": "O",
        }
        for change in (
            {"status": "CS"},
            {"status": "REJECTED"},
            {"status": True},
            {"status": "ZZZ"},
            {"orderNo": "-"},
            {"orderNo": "0"},
            {"orderNo": True},
            {"orderNo": " "},
            {"rejectReason": "rejected"},
            {"vol": 99},
            {"accountNo": "OTHER"},
            {"symbol": "OTHER"},
            {"price": 12.6},
            {"priceType": "ATO"},
        ):
            self.eq.place_order.return_value = base | change
            with (
                self.subTest(change=change),
                self.assertRaisesRegex(BrokerError, "ORDER_OUTCOME_UNKNOWN"),
            ):
                st.settrade_order(ENV, ORDER)


class SdkProcessTests(unittest.TestCase):
    def test_sdk_runs_in_disposable_home_without_unrelated_secrets(self):
        with tempfile.TemporaryDirectory() as folder:
            fake = Path(folder) / "settrade_v2.py"
            fake.write_text(
                """
import os
from pathlib import Path
from types import SimpleNamespace
__version__ = '2.3.0'
context = SimpleNamespace(request=lambda **kw: kw)
class Investor:
    def __init__(self, **kw):
        if os.environ.get('UNRELATED_TEST_SECRET') or Path.home().name == 'real-home':
            raise ValueError('unexpected environment')
        (Path.home() / 'sdk.log').write_text('only scratch')
        context.request()
    def Equity(self, **kw): return self
    def get_account_info(self): return {'cashBalance': 7}
    def get_portfolios(self): return {'portfolioList': []}
def check_request(**kw):
    if kw.get("allow_redirects") is not False or not kw.get("timeout"):
        raise RuntimeError("unsafe SDK request")
    return SimpleNamespace(status_code=200)
context.request = check_request
""",
                encoding="utf-8",
            )
            home = Path(folder) / "real-home"
            home.mkdir()
            env = {"HOME": str(home), "USERPROFILE": str(home), "UNRELATED_TEST_SECRET": "dummy"}
            with patch.object(sys, "path", [folder, *sys.path]), patch.dict(os.environ, env):
                self.assertEqual(st.settrade(ENV)[0]["quantity"], "7")
            self.assertEqual(list(home.iterdir()), [])
