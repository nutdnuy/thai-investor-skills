"""Read-only onboarding contract. No external account or network is used."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tests import SKILL

ENTRY = SKILL / "scripts/review.py"


class CommandTests(unittest.TestCase):
    def invoke(self, *args, code=0):
        env = {**os.environ, "WEBULL_APP_SECRET": "private-sentinel"}
        result = subprocess.run(
            [sys.executable, "-B", str(ENTRY), "webull", *args, "--json"],
            capture_output=True,
            encoding="utf-8",
            env=env,
            timeout=10,
        )
        self.assertEqual(code, result.returncode, result.stdout + result.stderr)
        self.assertNotIn("private-sentinel", result.stdout + result.stderr)
        return json.loads(result.stdout)

    def test_demo_is_offline_and_native_without_implicit_fx(self):
        result = self.invoke("demo")
        self.assertEqual(result["mode"], "webull_demo")
        self.assertEqual(result["status"], "complete")
        self.assertIsNone(result["total"])
        usd = result["native"]["USD"]
        self.assertEqual(
            (usd["total"], usd["cash"], usd["securities"]), ("3000.00", "500.00", "2500.00")
        )
        self.assertEqual(usd["cash_pct"], "16.67")
        self.assertEqual(usd["largest_position_pct"], "50.00")
        self.assertNotIn("US-DEMO", str(result))
        self.assertNotIn("instruments", result)

    def test_fx_and_details_must_be_requested(self):
        out = self.invoke("demo", "--usd-thb", "35", "--details")
        self.assertEqual(out["total"], "105000.00")
        self.assertEqual(out["instruments"][0]["symbol"], "US-DEMO")
        self.assertEqual(out["instruments"][0]["value"], "1500.00")
        self.assertEqual(out["rate_source"], "user")
        self.invoke("demo", "--usd-thb", "nan", code=2)
        self.invoke("demo", "--usd-thb", "-35", code=2)

    def test_no_activation_without_consent_no_credential_injection(self):
        for action in ("accounts", "live"):
            self.assertEqual(
                self.invoke(action, code=2)["error"]["code"], "WEBULL_CONSENT_REQUIRED"
            )
            self.assertEqual(
                self.invoke(action, "--confirm-read", code=2)["error"]["code"],
                "WEBULL_ENV_OVERRIDE",
            )
        for verb in ("buy", "sell", "order", "cancel", "withdraw", "watchlist", "login", "auth"):
            self.invoke(verb, code=2)
        self.invoke("live", "--account-id", "sensitive", code=2)
        self.invoke("live", "--endpoint", "not-a-host", code=2)

    def test_check_only_has_no_raw_data(self):
        result = self.invoke("demo", "--check-only")
        self.assertTrue(result["allocation_computed"])
        self.assertNotIn("3000", str(result))
        self.assertNotIn("USD", str(result))
        self.assertNotIn("native", result)

    def test_local_only_markdown(self):
        with tempfile.TemporaryDirectory() as work:
            target = Path(work).resolve() / "portfolio.md"
            cmd = [
                sys.executable,
                "-B",
                str(ENTRY),
                "webull",
                "demo",
                "--usd-thb",
                "35",
                "--local-report",
                str(target),
            ]
            res = subprocess.run(cmd, capture_output=True, text=True)
            self.assertEqual(res.returncode, 0, res.stderr)
            self.assertNotIn("105000", res.stdout)
            self.assertIn("105,000.00", target.read_text(encoding="utf-8"))
            self.assertIn("USD", target.read_text(encoding="utf-8"))
            self.assertEqual(subprocess.run(cmd, capture_output=True).returncode, 2)


class MappingTests(unittest.TestCase):
    def setUp(self):
        from review_core import webull_th

        self.service = webull_th
        self.balance = {
            "account_id": "sensitive-id",
            "total_cash_balance": "999999",
            "account_currency_assets": [
                {
                    "currency": "USD",
                    "cash_balance": "100",
                    "market_value": "50",
                    "buying_power": "11111",
                }
            ],
        }
        self.positions = [
            {
                "position_id": "hidden-id",
                "symbol": "DEMO",
                "instrument_type": "EQUITY",
                "currency": "USD",
                "quantity": "0.5",
                "last_price": "100",
            }
        ]

    def run_book(self, **kw):
        return self.service.analyze(self.balance, self.positions, **kw)

    def test_cash_only(self):
        self.positions = []
        self.balance["account_currency_assets"][0]["market_value"] = "0"
        self.assertEqual(self.run_book()["native"]["USD"]["cash_pct"], "100.00")
        self.balance["account_currency_assets"][0]["cash_balance"] = "0"
        self.assertIsNone(self.run_book()["native"]["USD"]["cash_pct"])

    def test_cash_and_fx_never_double_count_buying_power(self):
        from decimal import Decimal

        self.balance["account_currency_assets"].append(
            {"currency": "THB", "cash_balance": "500", "market_value": "0"}
        )
        out = self.run_book()
        self.assertIsNone(out["total"])
        self.assertEqual(out["native"]["USD"]["total"], "150.00")
        self.assertEqual(out["native"]["THB"]["total"], "500.00")
        self.assertEqual(self.run_book(rate=Decimal("34"))["total"], "5600.00")
        self.assertNotIn("sensitive-id", str(out))
        self.assertNotIn("hidden-id", str(out))

    def test_disagreeing_total_suppresses_aggregate(self):
        self.balance["account_currency_assets"][0]["market_value"] = "130"
        a = self.run_book()
        self.assertEqual(a["status"], "partial")
        self.assertIsNone(a["total"])
        self.assertNotIn("cash_pct", str(a))
        self.assertIn("WEBULL_MARKET_MISMATCH", str(a))

    def test_unknown_instruments_and_bad_numbers_are_never_zero(self):
        for k, v in [
            ("instrument_type", "OPTION"),
            ("currency", "EUR"),
            ("last_price", "NaN"),
            ("last_price", None),
            ("quantity", "-5"),
            ("symbol", "=unsafe"),
            ("quantity", "1e99999"),
        ]:
            with self.subTest(key=k), patch.dict(self.positions[0], {k: v}):
                self.assertEqual(self.run_book()["status"], "partial")
        self.balance["account_currency_assets"][0]["cash_balance"] = "-1"
        self.assertEqual(self.run_book()["status"], "partial")

    def test_duplicate_positions_or_cash_rows_fail_closed(self):
        self.positions.append(self.positions[0].copy())
        self.assertEqual(self.run_book()["status"], "partial")
        self.positions.pop()
        self.balance["account_currency_assets"] *= 2
        self.assertEqual(self.run_book()["status"], "partial")

    def test_incomplete_response_and_bad_shape(self):
        for value in [None, {}, {"has_more": True, "positions": self.positions}, [None]]:
            with self.subTest(value=value):
                self.assertEqual(self.service.analyze(self.balance, value)["status"], "partial")
        for bad in [
            {"has_next": True},
            {"next_cursor": "more"},
            {"account_currency_assets": []},
            {"account_currency_assets": [{"currency": "USD", "market_value": "50"}]},
        ]:
            with patch.dict(self.balance, bad):
                self.assertEqual(self.run_book()["status"], "partial")

    def test_unsupported_windows_dont_drop_hidden_leg(self):
        self.positions[0]["legs"] = [{"symbol": "other"}]
        self.assertEqual(self.run_book()["status"], "partial")

    def test_other_empty_wallets_accepted_only_if_verifiably_empty(self):
        side = {"currency": "HKD", "cash_balance": "0.00", "market_value": "0"}
        self.balance["account_currency_assets"].append(side)
        self.assertEqual(self.run_book()["status"], "complete")
        side["cash_balance"] = "0.01"
        self.assertEqual(self.run_book()["status"], "partial")

    def test_price_difference_retains_reported_currency_only(self):
        self.balance["account_currency_assets"][0]["market_value"] = "49.12"
        a = self.run_book()
        self.assertEqual(a["status"], "partial")
        self.assertEqual(a["broker_values"]["USD"]["securities"], "49.12")
        self.assertEqual(a["broker_values"]["USD"]["price_difference"], "0.88")
        self.assertIsNone(a["total"])
        self.assertNotIn("instruments", a)
