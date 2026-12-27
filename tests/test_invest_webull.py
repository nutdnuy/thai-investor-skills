"""Webull TH integration using the real bridge with only synthetic subprocess output."""

import hashlib
import json
from pathlib import Path
import subprocess
import unittest
from unittest.mock import patch

from invest_core import webull
from invest_core.broker_common import BrokerError
from review_core import webull_bridge
from review_core.csv_input import InputError


_ACCOUNT = "fake-cash-id"
_ALIAS = "C-" + hashlib.sha256(("webull-th:" + _ACCOUNT).encode()).hexdigest()[:10]
_ENV = {"THAI_INVESTOR_WEBULL_ALIAS": _ALIAS}
_ORDER = {"id": "ab" * 16, "side": "BUY", "price": "1.25", "quantity": "2", "symbol": "XYZ"}
_ACK = {"client_order_id": _ORDER["id"], "order_id": "TEST123"}


def result(payload, code=0):
    data = payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    return subprocess.CompletedProcess([], code, stdout=data, stderr=b"private-error")


class WebullTests(unittest.TestCase):
    def setUp(self):
        self.exe = Path("test/bin/webull")
        self.preflight = self.enterContext(
            patch.object(webull_bridge, "_preflight", return_value=self.exe)
        )
        self.run = self.enterContext(patch.object(subprocess, "run"))
        self.listing = result(
            [
                {"account_id": "other", "account_type": "CASH"},
                {"account_id": _ACCOUNT, "account_type": "CASH"},
            ]
        )

    def test_check_only_uses_existing_cash_review_without_any_identifiers_or_values(self):
        self.run.side_effect = [
            self.listing,
            result(
                {
                    "account_currency_assets": [
                        {"currency": "USD", "cash_balance": "111.22", "market_value": "0"}
                    ]
                }
            ),
            result([]),
        ]
        data = webull.webull(_ENV, check_only=True)
        self.assertTrue(data["check_only"])
        self.assertEqual(data["status"], "complete")
        for value in ("111.22", _ACCOUNT, _ALIAS, "instruments"):
            self.assertNotIn(value, str(data))
        self.assertEqual(
            [call.args[0][2] for call in self.run.call_args_list], ["list", "balance", "positions"]
        )
        self.assertEqual(self.run.call_args.args[0][-1], _ACCOUNT)

    def test_multiple_accounts_require_explicit_selection_even_for_reads(self):
        self.run.return_value = self.listing
        with self.assertRaisesRegex(BrokerError, "^WEBULL_SELECT_ACCOUNT$"):
            webull.webull({})
        self.run.assert_called_once()

    def test_only_pinned_cli_with_cash_account_and_confirmed_order_fields(self):
        with patch.dict("os.environ", {"BITKUB_API_SECRET": "private"}):
            self.run.side_effect = [self.listing, result(_ACK)]
            self.assertEqual(webull.webull_order(_ENV, _ORDER), "accepted")
        self.assertEqual(self.preflight.call_count, 2)
        self.assertEqual(self.run.call_count, 2)
        call = self.run.call_args
        cmd = call.args[0]
        self.assertEqual(cmd[:4], [str(self.exe), "order", "stock", "submit"])
        self.assertEqual(cmd[-1], "--yes")
        flags = dict(zip(cmd[4:-1:2], cmd[5:-1:2], strict=True))
        self.assertEqual(
            flags,
            {
                "--account-id": _ACCOUNT,
                "--symbol": "XYZ",
                "--side": "BUY",
                "--qty": "2",
                "--type": "LIMIT",
                "--limit-price": "1.25",
                "--time-in-force": "DAY",
                "--market": "US",
                "--session": "CORE",
                "--entrust-type": "QTY",
                "--client-order-id": _ORDER["id"],
            },
        )
        self.assertIs(call.kwargs["stdin"], subprocess.DEVNULL)
        self.assertIs(call.kwargs["stderr"], subprocess.DEVNULL)
        self.assertFalse(call.kwargs["shell"])
        self.assertNotIn("BITKUB_API_SECRET", call.kwargs["env"])
        self.assertEqual(call.kwargs["cwd"], self.exe.parent)

    def test_validate_order_and_alias_before_accessing_accounts(self):
        for alias in (None, "", _ACCOUNT, "C-123"):
            env = {} if alias is None else {"THAI_INVESTOR_WEBULL_ALIAS": alias}
            with self.subTest(alias=alias), self.assertRaises(BrokerError):
                webull.webull_order(env, _ORDER)
        for bad in (
            {"price": "0"},
            {"price": "nan"},
            {"side": "SHORT"},
            {"quantity": "0.5"},
            {"quantity": "-2"},
            {"symbol": "--help"},
            {"id": "missing"},
        ):
            with self.subTest(bad=bad), self.assertRaises(BrokerError):
                webull.webull_order(_ENV, {**_ORDER, **bad})
        self.preflight.assert_not_called()
        self.run.assert_not_called()

    def test_denies_unknown_and_margin_accounts_before_submission(self):
        for account, code in [
            ({"account_id": "other", "account_type": "CASH"}, "WEBULL_UNKNOWN_ACCOUNT"),
            ({"account_id": _ACCOUNT, "account_type": "MARGIN"}, "WEBULL_CASH_ONLY"),
        ]:
            self.run.reset_mock()
            self.run.return_value = result([account])
            with self.subTest(code=code), self.assertRaisesRegex(BrokerError, f"^{code}$"):
                webull.webull_order(_ENV, _ORDER)
            self.run.assert_called_once()
            self.assertEqual(self.run.call_args.args[0][1:], ["account", "list"])

    def test_recheck_the_executable_and_profile_before_order(self):
        self.preflight.side_effect = [self.exe, InputError("WEBULL_CLI_UNVERIFIED")]
        self.run.return_value = self.listing
        with self.assertRaisesRegex(BrokerError, "^WEBULL_CLI_UNVERIFIED$"):
            webull.webull_order(_ENV, _ORDER)
        self.run.assert_called_once()

    def test_unknown_result_does_not_leak_or_replay(self):
        for reply in (
            subprocess.TimeoutExpired("private", 10),
            OSError("private"),
            result(_ACK, code=1),
            result({"order_id": "TEST123"}),
            result({"client_order_id": _ORDER["id"]}),
            result({**_ACK, "error_code": "private"}),
            result({**_ACK, "client_order_id": "other"}),
            result(
                b'{"order_id":"private","order_id":"X","client_order_id":"'
                + _ORDER["id"].encode()
                + b'"}'
            ),
            result(b"private"),
        ):
            self.run.reset_mock()
            self.run.side_effect = [self.listing, reply]
            with self.assertRaisesRegex(BrokerError, "^ORDER_OUTCOME_UNKNOWN$"):
                webull.webull_order(_ENV, _ORDER)
            self.assertEqual(self.run.call_count, 2)
