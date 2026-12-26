import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests import SKILL

DEMO = SKILL / "assets/demo"
CLI = SKILL / "scripts/review.py"


class ReviewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory(prefix="พอร์ต มีช่องว่าง ")
        self.addCleanup(tmp.cleanup)
        self.here = Path(tmp.name).resolve()
        for p in DEMO.iterdir():
            (self.here / p.name).write_bytes(p.read_bytes())

    def cli(self, *args, code=0):
        proc = subprocess.run(
            [sys.executable, "-B", str(CLI), *args],
            cwd=self.here,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(proc.returncode, code, proc.stderr + proc.stdout)
        return proc

    def data(self, *args, code=0):
        return json.loads(self.cli(*args, "--json", code=code).stdout)

    def compare(self, *extra, **kwargs):
        return self.data("compare", "--positions", "positions.csv", *extra, **kwargs)

    def rewrite(self, name, before, after):
        p = self.here / name
        text = p.read_text(encoding="utf8")
        self.assertIn(before, text)
        p.write_text(text.replace(before, after), encoding="utf8")

    def test_demo_and_region_free_doctor(self):
        self.assertEqual(self.data("doctor")["status"], "ready")
        a = self.data("demo")
        self.assertEqual(a["mode"], "synthetic")
        self.assertEqual(a["status"], "complete")
        self.assertEqual(a["period"][0], "2026-11-30T23:00:00+07:00")
        self.assertEqual(
            (a["opening"], a["closing"], a["external_net"], a["after_flows"]),
            ("100000.00", "104650.00", "5000.00", "-350.00"),
        )
        self.assertEqual(
            a["components"], {"price": "1750.00", "fx": "-2100.00", "unexplained": "0.00"}
        )
        self.assertEqual(a["evidence"]["fx"], ["positions.csv#4", "positions.csv#7"])
        self.assertEqual(a, self.data("demo"))

    def test_what_if(self):
        a = self.data("demo", "--end-usd-thb", "35")
        self.assertEqual(
            (a["closing"], a["after_flows"], a["scenario_delta"]),
            ("106750.00", "1750.00", "2100.00"),
        )
        self.assertEqual(a["components"]["fx"], "0.00")
        self.assertEqual(a["mode"], "scenario")
        self.assertEqual(self.data("demo")["closing"], "104650.00")
        self.data("demo", "--end-usd-thb", "NaN", code=2)

    def test_thai_snapshot_and_as_of(self):
        x = self.data("snapshot", "--positions", "one-day-th.csv")
        self.assertEqual(x["total"], "104650.00")
        self.assertEqual(x["weights_pct"], {"US": "33.11", "CASH": "19.11", "TH": "47.78"})
        self.assertNotIn("after_flows", x)
        a = self.data("snapshot", "--positions", "positions.csv", "--as-of", "2026-11-30")
        self.assertEqual(a["total"], "100000.00")
        self.assertEqual(a["by_account"], {"local": "65000.00", "foreign": "35000.00"})
        self.data("snapshot", "--positions", "positions.csv", code=2)

    def test_unknown_flow_or_unknown_activity(self):
        a = self.compare()
        self.assertEqual(a["change"], "4650.00")
        self.assertIsNone(a["after_flows"])
        self.assertEqual(a["status"], "partial")
        self.assertIsNone(self.compare("--flows", "flows.csv")["external_net"])
        self.assertIsNone(self.compare("--manifest", "manifest.json")["external_net"])
        self.rewrite("manifest.json", '"trades": "none"', '"trades": "unknown"')
        b = self.compare("--flows", "flows.csv", "--manifest", "manifest.json")
        self.assertEqual(b["after_flows"], "-350.00")
        self.assertIsNone(b["components"]["price"])
        self.assertIsNone(b["components"]["fx"])
        self.assertEqual(b["status"], "partial")

    def test_withdrawal_and_mismatched_cash(self):
        with (self.here / "flows.csv").open("a") as f:
            f.write("2026-12-10T12:00:00+07:00,local,F002,withdrawal,2000,THB\n")
        flags = ("--flows", "flows.csv", "--flows-complete", "--constant-holdings")
        self.assertEqual(self.compare(*flags)["status"], "partial")
        self.rewrite("positions.csv", "20000,1,THB", "18000,1,THB")
        b = self.compare(*flags)
        self.assertEqual(b["external_net"], "3000.00")
        self.assertEqual(b["after_flows"], "-350.00")
        self.assertEqual(b["status"], "complete")

    def test_missing_fx_or_account(self):
        self.rewrite("positions.csv", "105,USD,33", "105,USD,")
        result = self.compare("--flows", "flows.csv", "--manifest", "manifest.json")
        self.assertIsNone(result["closing"])
        self.assertEqual(result["end"]["native_subtotals"], {"USD": "1050.00", "THB": "70000.00"})
        self.assertIsNone(result["after_flows"])
        self.assertIsNone(result["end"]["weights_pct"])
        self.assertEqual(result["warnings"][0]["row"], 7)
        self.rewrite(
            "positions.csv", "2026-12-15T23:00:00+07:00,foreign,US,US-DEMO,10,105,USD,", ""
        )
        result = self.compare()
        self.assertIsNone(result["change"])
        self.assertIsNone(result["closing"])
        self.assertEqual(result["status"], "partial")

    def test_duplicated_flows_and_positions(self):
        for name in ["flows.csv", "positions.csv"]:
            p = self.here / name
            original = p.read_text()
            p.write_text(original + original.splitlines()[-1] + "\n")
            x = self.compare("--flows", "flows.csv", "--manifest", "manifest.json", code=2)
            self.assertIn("DUPLICATE", x["error"]["code"])
            p.write_text(original)

    def test_unexpected_quantity_or_manifest(self):
        self.rewrite("positions.csv", ",10,105,", ",12,105,")
        a = self.compare("--flows", "flows.csv", "--manifest", "manifest.json")
        self.assertEqual(a["status"], "partial")
        self.assertIsNone(a["components"]["price"])
        self.rewrite("manifest.json", "2026-11-30", "2026-11-28")
        self.compare("--flows", "flows.csv", "--manifest", "manifest.json", code=2)

    def test_cash_transfer_and_no_flows(self):
        p = self.here / "positions.csv"
        p.write_text(
            p.read_text().splitlines()[0]
            + "\n"
            + "\n".join(
                f"2026-11-{day}T10:00:00Z,{alias},CASH,THB,{q},1,THB,1"
                for day, alias, q in [
                    (10, "A", 30000),
                    (10, "B", 10000),
                    (15, "A", 25000),
                    (15, "B", 15000),
                ]
            )
        )
        a = self.compare("--no-external-flows", "--constant-holdings")
        self.assertEqual(a["external_net"], "0.00")
        self.assertEqual(a["after_flows"], "0.00")
        self.assertEqual(a["closing"], "40000.00")

    def test_redaction_and_private_report(self):
        args = (
            "compare",
            "--positions",
            "positions.csv",
            "--flows",
            "flows.csv",
            "--manifest",
            "manifest.json",
            "--local-report",
            "private.md",
        )
        p = self.cli(*args)
        self.assertNotIn("350", p.stdout + p.stderr)
        out = self.here / "private.md"
        self.assertIn("350", out.read_text(encoding="utf-8"))
        if os.name == "posix":
            self.assertEqual(out.stat().st_mode & 0o077, 0)
        self.cli(*args, code=2)
        q = self.cli("snapshot", "--positions", "SensitiveRecord123.csv", "--json", code=2)
        self.assertNotIn("SensitiveRecord123", q.stderr + q.stdout)

    def test_inspect_no_sensitive_first_row_or_unknown_header(self):
        self.rewrite("positions.csv", "price,currency", "client_private,currency")
        x = self.cli("inspect", "--positions", "positions.csv", "--headers-only", "--json")
        self.assertNotIn("client_private", x.stdout)
        self.assertNotIn("TH-DEMO", x.stdout)
        self.assertEqual(json.loads(x.stdout)["unknown"], [6])

    def test_same_position_twice_in_different_currency_or_case(self):
        p = self.here / "positions.csv"
        original = p.read_text()
        for data in ("US-DEMO,10,3465,THB,1", "us-demo,10,105,USD,33"):
            p.write_text(original + "2026-12-15T23:00:00+07:00,foreign,US," + data + "\n")
            self.assertEqual(self.compare(code=2)["error"]["code"], "DUPLICATE_POSITION")

    def test_private_report_rejects_linked_folder(self):
        real = self.here / "out"
        real.mkdir()
        try:
            (self.here / "linked").symlink_to(real, target_is_directory=True)
        except OSError:
            self.skipTest("Cannot create directory links")
        self.cli("demo", "--local-report", "linked/report.md", code=2)
        self.assertFalse((real / "report.md").exists())

    def test_as_of_incomplete_accounts(self):
        p = self.here / "positions.csv"
        p.write_text("\n".join(p.read_text().splitlines()[:-1]) + "\n")
        a = self.data("snapshot", "--positions", "positions.csv", "--as-of", "2026-12-15")
        self.assertIsNone(a["total"])
        self.assertEqual(a["warnings"][0]["code"], "MISSING_ACCOUNT")

    def test_source_evidence_and_minimized_summary(self):
        self.rewrite("positions.csv", "2026-12-15T23:00:00+07:00", "2026-12-15T16:00:00Z")
        x = self.compare()
        self.assertIn("2026-12-15T16:00:00Z", str(x["evidence"]))
        self.assertIn("33", str(x["evidence"]))
        self.assertEqual(x["period"][1], "2026-12-15T23:00:00+07:00")
        y = self.compare("--summary-only")
        self.assertEqual(y["evidence"], {})
        self.assertNotIn("foreign", str(y))

    def test_snapshot_does_not_omit_bangkok_rollover(self):
        self.rewrite("one-day-th.csv", "2026-12-15T23:00:00+07:00", "2026-12-14T20:00:00Z")
        a = self.data("snapshot", "--positions", "one-day-th.csv", "--as-of", "2026-12-15")
        self.assertEqual(a["as_of"], "2026-12-15T03:00:00+07:00")
        self.assertIn("2026-12-14T20:00:00Z", str(a["evidence"]))

    def test_opt_in_instrument_totals_merge_same_ticker_across_accounts(self):
        p = self.here / "one-day-th.csv"
        with p.open("a", encoding="utf8") as f:
            f.write("2026-12-15T23:00:00+07:00,other,US,US-DEMO,10,105,USD,33\n")
        a = self.data("snapshot", "--positions", p)
        self.assertEqual(
            a["instruments"][0],
            {"market": "US", "asset_id": "US-DEMO", "value": "69300.00", "weight_pct": "49.75"},
        )
        self.assertNotIn("US-DEMO", str(self.data("snapshot", "--positions", p, "--summary-only")))

    def test_zero_total_and_missing_rate_are_not_weights(self):
        self.rewrite("one-day-th.csv", "105,USD,33", "105,USD,")
        a = self.data("snapshot", "--positions", "one-day-th.csv")
        self.assertIsNone(a["instruments"])
        self.assertIsNone(a["weights_pct"])

    def test_narrow_consent_total_only(self):
        a = self.data("snapshot", "--positions", "one-day-th.csv", "--total-only")
        self.assertEqual(a["total"], "104650.00")
        for sensitive in ("foreign", "US-DEMO", "34650", "1050.00", "20,000", "weights", "rates"):
            self.assertNotIn(sensitive, str(a))

    def test_ledger_period_edges_and_unconfirmed_flows(self):
        self.rewrite("flows.csv", "2026-12-10T10:00:00", "2026-12-15T23:00:00")
        a = self.compare("--flows", "flows.csv", "--flows-complete")
        self.assertEqual(a["after_flows"], "-350.00")
        self.rewrite("flows.csv", "2026-12-15T23:00:00", "2026-11-30T23:00:00")
        self.assertEqual(
            self.compare("--flows", "flows.csv", code=2)["error"]["code"], "FLOW_OUTSIDE_SCOPE"
        )

    def test_invalid_manifest_cannot_grant_scope_or_network(self):
        self.rewrite("manifest.json", '"complete"', '"unknown"')
        self.assertEqual(
            self.compare("--manifest", "manifest.json", code=2)["error"]["code"], "INCOMPLETE_SCOPE"
        )
        self.data("compare", "--positions", "https://example.invalid/file.csv", code=2)
        self.compare("--no-external-flows", "--flows", "flows.csv", code=2)
