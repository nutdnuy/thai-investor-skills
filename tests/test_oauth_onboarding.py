"""Offline end-to-end exercise: only the browser and remote HTTP are simulated."""

import contextlib
import io
import json
import threading
import unittest
from unittest.mock import patch
from urllib import parse, request

from review import main
from review_core import webull_cloud as cloud
from review_core.csv_input import InputError


class OfflineOnboarding(unittest.TestCase):
    def setUp(self):
        self.phases = []
        self.grant = "account:read"
        self.registration = "account:read market:read"
        self.state = {}
        self.input_name = "accountId"

    def visit(self, url, **kwargs):
        self.assertTrue(url.startswith(cloud.LOGIN + "?"))
        query = parse.parse_qs(parse.urlsplit(url).query)
        self.assertEqual(query["scope"], ["account:read"])
        redirect = query["redirect_uri"][0]
        self.assertEqual(parse.urlsplit(redirect).hostname, "127.0.0.1")

        def callback():
            auth_return = (
                redirect + "?" + parse.urlencode({"code": "local-test", "state": query["state"][0]})
            )
            with request.build_opener(request.ProxyHandler({})).open(
                auth_return, timeout=4
            ) as response:
                self.state["message"] = response.read()

        self.thread = threading.Thread(target=callback, daemon=True)
        self.thread.start()
        return True

    def server(self, url, payload, headers=None):
        if url == cloud.REGISTER:
            self.phases.append("register")
            self.assertEqual(payload["scope"], "account:read")
            return {"client_id": "test-client", "scope": self.registration}, None
        if url == cloud.TOKEN:
            self.phases.append("exchange")
            self.assertEqual(payload["code"], "local-test")
            return {
                "scope": self.grant,
                "access_token": "synthetic-bearer",
                "token_type": "bearer",
            }, None
        self.assertEqual(url, cloud.MCP)
        self.assertEqual(headers["Authorization"], "Bearer synthetic-bearer")
        method = payload["method"]
        if method == "initialize":
            result = {"protocolVersion": "2025-06-18"}
        elif method == "notifications/initialized":
            return {}, None
        elif method == "tools/list":
            schema = (
                {"type": "object", "properties": {self.input_name: {"type": "string"}}}
                if self.input_name
                else {"type": "object", "properties": {}}
            )
            result = {
                "tools": [
                    {"name": t, "inputSchema": schema}
                    for t in (*cloud.TOOLS, "place_stock_instruction")
                ]
            }
        else:
            self.assertEqual(method, "tools/call")
            name = payload["params"]["name"]
            self.phases.append(name)
            if name != cloud.TOOLS[0]:
                expected = {self.input_name: "private-identifier"} if self.input_name else {}
                self.assertEqual(payload["params"]["arguments"], expected)
            data = {
                "get_account_list": [
                    {"accountType": "CASH", "accountId": "private-identifier", "regionId": "th"}
                ],
                "get_account_balance": {
                    "accountCurrencyAssets": [
                        {
                            "currency": "USD",
                            "cashBalance": "80",
                            "marketValue": "240",
                            "buyingPower": "880",
                        }
                    ]
                },
                "get_account_positions": [
                    {
                        "instrumentType": "EQUITY",
                        "symbol": "SAMPLE",
                        "currency": "USD",
                        "quantity": "12",
                        "lastPrice": "20",
                    }
                ],
            }[name]
            result = {"structuredContent": {"data": data}}
        return {"id": payload["id"], "jsonrpc": "2.0", "result": result}, "test-session"

    def exercise(self, *flags):
        out, err = io.StringIO(), io.StringIO()
        with (
            patch.object(cloud, "_post", side_effect=self.server),
            patch.object(cloud.webbrowser, "open", side_effect=self.visit),
            contextlib.redirect_stdout(out),
            contextlib.redirect_stderr(err),
        ):
            code = main(["webull", "cloud", "--confirm-read", "--json", *flags])
        if hasattr(self, "thread"):
            self.thread.join(timeout=5)
            self.assertIn(b"received", self.state["message"])
        for private in (
            "private-identifier",
            "synthetic-bearer",
            "local-test",
            "test-client",
            "?state=",
        ):
            self.assertNotIn(private, out.getvalue() + err.getvalue())
        return code, json.loads(out.getvalue())

    def test_registration_and_access_have_distinct_read_only_scope_checks(self):
        code, response = self.exercise("--usd-thb", "35")
        self.assertEqual(code, 0, response)
        self.assertEqual(self.phases, ["register", "exchange", *cloud.TOOLS])
        self.assertEqual(response["total"], "11200.00")
        self.assertEqual(response["native"]["USD"]["cash_pct"], "25.00")

    def test_server_with_zero_argument_reads_for_single_account(self):
        self.registration = "account:read"
        self.input_name = None
        code, response = self.exercise("--check-only")
        self.assertEqual(code, 0, response)
        self.assertTrue(response["allocation_computed"])
        self.assertNotIn("native", response)
        self.assertNotIn("total", response)

    def test_overscoped_registration_blocks_browser(self):
        self.registration = "account:read order:write"
        code, response = self.exercise()
        self.assertEqual(code, 2)
        self.assertEqual(response["error"]["code"], "WEBULL_CLOUD_WRITE_SCOPE")
        self.assertEqual(response["error"]["stage"], "registration")
        self.assertEqual(self.phases, ["register"])

    def test_bad_grant_suppresses_account_access_and_keeps_error_local(self):
        self.registration = "account:read"
        self.grant = "account:read instruction:all"
        code, response = self.exercise()
        self.assertEqual(code, 2)
        self.assertEqual(response["error"]["stage"], "token")
        self.assertEqual(response["error"]["code"], "WEBULL_CLOUD_WRITE_SCOPE")
        self.assertEqual(self.phases, ["register", "exchange"])

    def test_wrong_issuer_does_not_reach_token_exchange(self):
        with self.assertRaises(InputError):
            cloud._callback(
                "/cb?code=test-only&state=match&iss=https%3A%2F%2Fexample.invalid", "match"
            )

    def test_colliding_region_fields_are_not_resolved_silently(self):
        reader = cloud.Cloud()
        row = {"account_type": "CASH", "account_id": "test", "region": "th", "region_id": "us"}
        with (
            patch.object(reader, "connect"),
            patch.object(reader, "_read", return_value=[row]) as read,
        ):
            with self.assertRaises(InputError):
                reader.fetch()
            self.assertEqual(read.call_count, 1)
