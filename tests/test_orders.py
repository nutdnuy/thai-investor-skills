"""End-to-end ticket gates with a synthetic provider and a private local database."""

import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from invest import parse
from invest_core import brokers, journey, orders
from invest_core.broker_common import BrokerError, amount


class TradingTests(unittest.TestCase):
    def setUp(self):
        home = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.enterContext(patch.object(Path, "home", return_value=home))
        self.db = journey.connect(True)
        self.addCleanup(self.db.close)
        self.env = dict(
            BITKUB_API_KEY="test-key",
            BITKUB_API_SECRET="test-secret",
            THAI_INVESTOR_ENABLE="bitkub:live",
            THAI_INVESTOR_MAX_THB="500",
        )
        self.approve = self.enterContext(patch("invest_core.approval.confirm"))
        self.send = self.enterContext(
            patch("invest_core.digital.bitkub_order", return_value="accepted")
        )

    def ticket(self):
        args = parse(
            "preview --route live --side BUY --symbol BTC_THB --limit 2000000 --budget-thb 500".split()
        )
        return orders.preview(self.db, args, "bitkub", self.env)["order"]["id"]

    def resolve(self, ticket, outcome):
        return orders.reconcile(
            self.db, parse(["reconcile", ticket, "--outcome", outcome, "--verified-at-broker"])
        )

    def test_confirmed_at_most_once_and_no_fill_assumed(self):
        ticket = self.ticket()
        r = orders.submit(self.db, ticket, self.env)
        self.assertEqual(r["status"], "accepted")
        self.assertFalse(r["fill_verified"])
        self.assertEqual(self.send.call_args.args[1], self.approve.call_args.args[0])
        with self.assertRaisesRegex(BrokerError, "TICKET_USED"):
            orders.submit(self.db, ticket, self.env)
        self.approve.assert_called_once()
        self.send.assert_called_once()
        with self.assertRaisesRegex(BrokerError, "NOT_RECONCILABLE"):
            self.resolve(ticket, "not_sent")
        self.assertEqual(self.resolve(ticket, "filled")["source"], "user")

    def test_cancel_and_timeout(self):
        ticket = self.ticket()
        self.approve.side_effect = BrokerError("APPROVAL_CANCELLED")
        with self.assertRaisesRegex(BrokerError, "APPROVAL_CANCELLED"):
            orders.submit(self.db, ticket, self.env)
        with self.assertRaisesRegex(BrokerError, "TICKET_USED"):
            orders.submit(self.db, ticket, self.env)
        expired = self.ticket()
        with patch("time.time", return_value=1):
            with self.assertRaisesRegex(BrokerError, "TICKET_EXPIRED"):
                orders.submit(self.db, expired, self.env)
        self.send.assert_not_called()

    def test_unknown_outcome_prevents_another_order_until_verified(self):
        first, second = self.ticket(), self.ticket()
        self.send.side_effect = TimeoutError("private")
        with self.assertRaisesRegex(BrokerError, "^ORDER_OUTCOME_UNKNOWN$"):
            orders.submit(self.db, first, self.env)
        with self.assertRaisesRegex(BrokerError, "RECONCILE_FIRST"):
            orders.submit(self.db, second, self.env)
        with self.assertRaisesRegex(BrokerError, "BROKER_VERIFICATION_REQUIRED"):
            orders.reconcile(self.db, parse(["reconcile", first, "--outcome", "cancelled"]))
        self.approve.assert_called_once()
        self.send.assert_called_once()
        self.resolve(first, "open")
        self.send.side_effect = None
        self.assertEqual(orders.submit(self.db, second, self.env)["status"], "accepted")

    def test_changed_while_waiting_or_bad_cap(self):
        ticket = self.ticket()
        with self.assertRaisesRegex(BrokerError, "ORDER_LIMIT_REQUIRED"):
            orders.submit(self.db, ticket, self.env | {"THAI_INVESTOR_MAX_THB": ""})

        def invalidate(*_):
            with self.db:
                self.db.execute("UPDATE tickets SET status='sending'")

        self.approve.side_effect = invalidate
        with self.assertRaisesRegex(BrokerError, "RECONCILE_FIRST"):
            orders.submit(self.db, ticket, self.env)
        self.send.assert_not_called()

    def test_saved_total_is_never_trusted(self):
        ticket = self.ticket()
        item = orders.journal(self.db)["orders"][0]["order"]
        item["limit_measure"] = "1"
        with self.db:
            self.db.execute("UPDATE tickets SET payload=?", (json.dumps(item),))
        with self.assertRaisesRegex(BrokerError, "INVALID_TICKET"):
            orders.submit(self.db, ticket, self.env)
        self.approve.assert_not_called()
        self.send.assert_not_called()

    def test_five_routes_and_unit_conventions(self):
        for broker, market, symbol, position, unit, measured, total in (
            ("webull", None, "XYZ", None, "shares", "USD", "20"),
            ("settrade", "equity", "XXX", None, "shares", "THB", "20"),
            ("settrade", "tfex", "S50Z99", "CLOSE", "contracts", "CONTRACTS", "2"),
            ("mt5", None, "EURUSD.m", None, "lots", "LOTS", "2"),
            ("bitkub", None, "BTC_THB", None, "BTC", "THB", "20"),
            ("innovestx", None, "BTC_THB", None, "BTC", "THB", "20"),
        ):
            with self.subTest(broker=broker, market=market):
                row = orders.quote(
                    broker, "paper", symbol, "SELL", "2", None, "10", market, position, {}
                )
                self.assertEqual(row["symbol"], symbol)
                self.assertEqual(
                    (row["unit"], row["limit_unit"], row["limit_measure"]), (unit, measured, total)
                )

    def test_market_and_route_changes(self):
        args = parse(
            "preview --market tfex --position OPEN --symbol ABC --side BUY --quantity 2 --limit 10 --route sandbox".split()
        )
        env = dict(
            SETTRADE_APP_ID="a",
            SETTRADE_APP_SECRET="b",
            SETTRADE_APP_CODE="SANDBOX",
            SETTRADE_ACCOUNT_NO="test",
            SETTRADE_MARKET="tfex",
        )
        t = orders.preview(self.db, args, "settrade", env)["order"]["id"]
        with self.assertRaisesRegex(BrokerError, "MARKET_MISMATCH"):
            orders.submit(self.db, t, env | {"SETTRADE_MARKET": "equity"})
        with self.assertRaisesRegex(BrokerError, "ROUTE_MISMATCH"):
            orders.submit(self.db, t, env | {"SETTRADE_BROKER_ID": "041"})
        with self.assertRaisesRegex(BrokerError, "ROUTE_MISMATCH"):
            orders.quote("mt5", "live", "EURUSD", "BUY", "1", None, "1", None, None, {})
        self.approve.assert_not_called()

    def test_invalid_amounts_and_symbols(self):
        for x in ("-1", "0", "1e-2", "1,000", "NaN", "inf", ".1", "01.0", "1\n", True):
            with self.assertRaises(BrokerError):
                orders.positive(x)
        for x in (None, False, float("nan"), float("inf"), "1e99", {}, "0.2 EUR"):
            with self.assertRaises(BrokerError):
                amount(x)
        for symbol in ("<script>", "", "A B", "--yes", "A\n"):
            with self.assertRaises(BrokerError):
                orders.quote("webull", "paper", symbol, "BUY", "1", None, "10", None, None, {})

    def test_portfolio_scope(self):
        row = {"symbol": "BTC", "quantity": "0.01", "kind": "asset"}
        with patch("invest_core.digital.bitkub", return_value=[row]) as read:
            with self.assertRaises(BrokerError):
                brokers.portfolio("bitkub", self.env, parse(["portfolio"]))
            read.assert_not_called()
            for flag in ("--check-only", None, "--details"):
                args = parse(["portfolio", "--confirm-read"] + ([flag] if flag else []))
                data = brokers.portfolio("bitkub", self.env, args)
                self.assertEqual("BTC" in str(data), flag == "--details")
                self.assertEqual("positions" in data, flag != "--check-only")
        self.send.assert_not_called()

    @unittest.skipUnless(os.name == "posix", "POSIX permissions")
    def test_permissions(self):
        folder = Path.home() / ".thai-investor"
        self.assertEqual(folder.stat().st_mode & 0o777, 0o700)
        self.assertEqual((folder / "journey.db").stat().st_mode & 0o777, 0o600)
        folder.chmod(0o755)
        with self.assertRaisesRegex(BrokerError, "UNSAFE_STORAGE"):
            journey.connect()
