"""Fake browser, real loopback HTTP. No broker credentials, logins or trade calls."""

from concurrent.futures import ThreadPoolExecutor
from http.client import HTTPConnection
import os
import re
import time
import unittest
from unittest.mock import patch
from urllib.parse import urlencode, urlsplit

from invest_core import approval, orders
from invest_core.broker_common import BrokerError


class ApprovalTests(unittest.TestCase):
    def setUp(self):
        self.order = orders.quote(
            "settrade", "paper", "BBL", "BUY", "100", None, "100.00", "equity", None, {}
        )
        self.order.update(route="sandbox", account_ref="TEST")
        self.pool = self.enterContext(ThreadPoolExecutor(max_workers=1))

    def browser(self, url, decision, symbol):
        parsed = urlsplit(url)
        self.assertEqual(parsed.hostname, "127.0.0.1")
        origin = "http://" + parsed.netloc

        def request(method, path, fields=None, site=origin):
            con = HTTPConnection(parsed.hostname, parsed.port, timeout=3)
            try:
                con.request(
                    method,
                    path,
                    urlencode(fields) if fields else None,
                    headers={"Origin": site, "Content-Type": "application/x-www-form-urlencoded"},
                )
                response = con.getresponse()
                return response.status, response.read().decode()
            finally:
                con.close()

        self.assertEqual(request("GET", "/")[0], 404)
        status, html = request("GET", parsed.path)
        self.assertEqual(status, 200)
        self.assertIn("10,000.00 THB", html)
        self.assertIn("ส่งเข้าระบบทดสอบ", html)
        self.assertNotIn("{{", html)
        fields = dict(token="bad", decision=decision, symbol=symbol)
        self.assertEqual(request("POST", parsed.path, fields)[0], 403)
        fields["token"] = re.search('name="token" value="([^"]+)"', html)[1]
        self.assertEqual(request("POST", parsed.path, fields, "https://example.org")[0], 403)
        self.assertEqual(request("POST", parsed.path, fields)[0], 200)

    def test_browser_decisions(self):
        for decision, symbol, expected in (
            ("approve", "BBL", True),
            ("approve", "wrong", False),
            ("cancel", "BBL", False),
        ):

            def launch(url):
                self.result = self.pool.submit(self.browser, url, decision, symbol)
                return True

            with (
                self.subTest(decision=decision, symbol=symbol),
                patch.object(approval, "_open_browser", side_effect=launch),
            ):
                try:
                    approval.confirm(self.order, time.time() + 4)
                    approved = True
                except BrokerError as error:
                    self.assertEqual(error.code, "APPROVAL_CANCELLED")
                    approved = False
                self.result.result(timeout=5)
                self.assertEqual(approved, expected)

    def test_clean_launcher_and_no_browser(self):
        with (
            patch.dict(os.environ, SETTRADE_PIN="fake-pin", BROWSER="fake-browser"),
            patch.object(approval.subprocess, "run") as run,
        ):
            run.return_value.returncode = 1
            with self.assertRaisesRegex(BrokerError, "BROWSER_UNAVAILABLE"):
                approval.confirm(self.order, time.time() + 2)
            self.assertNotIn("fake-pin", str(run.call_args))
            self.assertNotIn("fake-browser", str(run.call_args))

    def test_expired_without_decision(self):
        with patch.object(approval, "_open_browser", return_value=True):
            with self.assertRaisesRegex(BrokerError, "APPROVAL_CANCELLED"):
                approval.confirm(self.order, time.time() - 1)
