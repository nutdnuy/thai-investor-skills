"""Exercise the installed agent entry point in a clean home with no credentials."""

import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests import INVEST


class InvestorCLI(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(prefix="นักลงทุน ")
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name).resolve()
        self.env = {k: v for k, v in os.environ.items() if k in {"SYSTEMROOT", "PATH"}}
        self.env.update(HOME=str(self.root), USERPROFILE=str(self.root))

    def cli(self, *args, error=None):
        p = subprocess.run(
            [sys.executable, "-B", str(INVEST / "scripts/invest.py"), *args],
            cwd=self.root,
            env=self.env,
            capture_output=True,
            encoding="utf-8",
            timeout=10,
        )
        self.assertEqual(p.stderr, "")
        self.assertEqual(p.returncode, 2 if error else 0, p.stdout)
        data = json.loads(p.stdout)
        if error:
            self.assertEqual(data["error"], error)
        return data

    def test_first_run_demo_and_resume(self):
        first = self.cli()
        self.assertEqual(first["status"], "onboarding")
        self.assertEqual(
            set(first["brokers"]), {"webull", "bitkub", "innovestx", "mt5", "settrade"}
        )
        self.assertEqual(self.cli("demo")["status"], "simulated")
        self.assertFalse((self.root / ".thai-investor").exists())
        self.cli("onboard", "--broker", "webull")
        self.assertEqual(self.cli("start")["status"], "ready")
        self.assertEqual(self.cli("start")["broker"], "webull")
        self.cli("onboard", "--broker", "bitkub")
        self.assertEqual(self.cli("start")["broker"], "bitkub")

    def test_journey_progress_and_history(self):
        self.cli("review", error="ONBOARD_FIRST")
        self.cli("onboard", "--broker", "settrade")
        result = self.cli(
            "plan",
            "--goal",
            "home",
            "--target-thb",
            "500000",
            "--monthly-thb",
            "10000",
            "--months",
            "36",
            "--risk",
            "low",
        )
        self.assertEqual(result["status"], "planned")
        self.cli("checkpoint", "--current-thb", "100000", "--tag", "deposit")
        data = self.cli("review")
        self.assertEqual(data["progress_pct"], "20.00")
        self.assertEqual(data["gap_after_contributions_thb"], "40000.00")
        self.assertEqual(data["required_monthly_thb"], "11111.12")
        self.assertEqual(data["latest"]["tag"], "deposit")
        self.assertNotIn("target_thb", self.cli("start"))
        self.cli("onboard", "--broker", "bitkub")
        self.assertEqual(self.cli("review")["plan"]["goal"], "home")

    def test_paper_ticket_is_one_use_and_never_promoted(self):
        self.cli("onboard", "--broker", "bitkub")
        flags = ["--side", "BUY", "--symbol", "BTC_THB", "--limit", "3500000"]
        self.cli("preview", *flags, "--quantity", "1", error="USE_BUDGET_THB")
        data = self.cli("preview", *flags, "--budget-thb", "1500")
        self.assertEqual(data["order"]["unit"], "THB")
        ticket = data["order"]["id"]
        self.assertEqual(self.cli("submit", ticket)["status"], "simulated")
        self.cli("submit", ticket, error="TICKET_USED")
        self.assertEqual(self.cli("journal")["orders"][0]["status"], "simulated")

    def test_credentials_and_errors_stay_local(self):
        self.cli("onboard", "--broker", "innovestx")
        self.env.update(INNOVESTX_API_KEY="private-value", INNOVESTX_API_SECRET="test-secret")
        self.cli("portfolio", error="READ_CONSENT_REQUIRED")
        self.assertNotIn("private-value", str(self.cli("check")))
        self.cli("check", "--secret", "private-value", error="INVALID_ARGUMENTS")
        args = [
            "preview",
            "--route",
            "live",
            "--side",
            "BUY",
            "--symbol",
            "BTC_THB",
            "--quantity",
            "0.001",
            "--limit",
            "2800000",
        ]
        ticket = self.cli(*args)["order"]["id"]
        self.cli("submit", ticket, error="TRADING_DISABLED")
        self.env["THAI_INVESTOR_ENABLE"] = "innovestx:live"
        self.env["THAI_INVESTOR_MAX_THB"] = "1000"
        self.cli("submit", ticket, error="ORDER_LIMIT_EXCEEDED")
        self.env["INNOVESTX_API_KEY"] = "another"
        self.cli("submit", ticket, error="ACCOUNT_CHANGED")
        for path in (self.root / ".thai-investor").iterdir():
            for value in (b"test-secret", b"private-value"):
                self.assertNotIn(value, path.read_bytes())

    def test_plan_without_a_broker_and_changing_goal(self):
        self.cli("onboard", "--broker", "none")
        self.cli("check", error="CHOOSE_BROKER")
        args = ["--monthly-thb", "500", "--target-thb", "5000", "--risk", "unsure", "--months", "5"]
        self.cli("plan", "--goal", "reserve", *args)
        self.cli("checkpoint", "--current-thb", "1000")
        self.assertEqual(self.cli("review")["progress_pct"], "20.00")
        self.cli("plan", "--goal", "home", *args)
        self.assertEqual(self.cli("review")["next"], "checkpoint")
