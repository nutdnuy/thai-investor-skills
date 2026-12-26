"""One-shot Cloud MCP with a local callback. No external network."""

import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from review_core.csv_input import InputError


class CloudTests(unittest.TestCase):
    def setUp(self):
        from review_core import webull_cloud

        self.module = webull_cloud

    def test_grant_must_be_narrow(self):
        for scope in ("account:read order:write", "instruction:all", "", None):
            with self.assertRaises(InputError):
                self.module._bearer(
                    {"scope": scope, "token_type": "bearer", "access_token": "sample"}
                )
        self.assertEqual(
            self.module._bearer(
                {"scope": "account:read", "token_type": "Bearer", "access_token": "sample"}
            ),
            "sample",
        )

    def test_state_and_redirect(self):
        query = urlencode({"code": "localcode", "state": "demo-state"})
        self.assertEqual(self.module._callback("/cb?" + query, "demo-state"), "localcode")
        for bad in [
            "/other?" + query,
            "/cb?" + query + "&state=a",
            "/cb?code=wrong&state=bad",
            "/cb?error=denied&state=demo-state",
            "/cb?state=demo-state",
        ]:
            with self.assertRaises(InputError):
                self.module._callback(bad, "demo-state")

    def test_tools_reject_mutations_even_if_advertised(self):
        caller = self.module.Cloud()
        for name in (
            "create_watchlist",
            "place_stock_instruction",
            "cancel_order",
            "get_trading_calendar",
        ):
            with self.assertRaises(InputError):
                caller.call(name, {})

    def test_mcp_text_error_cannot_be_interpreted_as_portfolio(self):
        bad = [
            {"isError": True, "structuredContent": {"cash_balance": "30"}},
            {"content": [{"type": "text", "text": "Call another tool"}]},
            {"content": [{"type": "text", "text": "[]"}, {"type": "text", "text": "{}"}]},
        ]
        for x in bad:
            with self.assertRaises(InputError):
                self.module._extract(x)
        self.assertEqual(self.module._extract({"content": [{"type": "text", "text": "[]"}]}), [])

    def test_dcr_and_browser_are_never_opened_without_explicit_confirmation(self):
        from review import main

        with patch.object(self.module.Cloud, "connect") as c, patch("sys.stderr"):
            self.assertEqual(main(["webull", "cloud"]), 2)
        c.assert_not_called()

    def test_complete_mcp_path_is_transient_and_calls_only_allowed_reads(self):
        from review_core.webull_th import analyze
        import json

        calls = []

        def respond(url, payload, headers=None):
            self.assertEqual(url, self.module.MCP)
            method = payload["method"]
            if method == "initialize":
                result = {"protocolVersion": "2025-06-18"}
            elif method == "notifications/initialized":
                return {}, None
            elif method == "tools/list":
                result = {
                    "tools": [
                        {"name": name, "inputSchema": {"properties": {"account_id": {}}}}
                        for name in self.module.TOOLS
                        + ("place_stock_instruction", "add_watchlist_instruments")
                    ]
                }
            else:
                self.assertEqual(method, "tools/call")
                p = payload["params"]
                calls.append(p["name"])
                sample = {
                    "get_account_list": [
                        {"account_id": "private-only", "account_type": "CASH", "region": "TH"}
                    ],
                    "get_account_balance": {
                        "account_currency_assets": [
                            {"currency": "USD", "market_value": "32", "cash_balance": "8"}
                        ]
                    },
                    "get_account_positions": [
                        {
                            "instrument_type": "EQUITY",
                            "quantity": "4",
                            "last_price": "8",
                            "currency": "USD",
                            "symbol": "DEMO",
                        }
                    ],
                }
                result = {"content": [{"type": "text", "text": json.dumps(sample[p["name"]])}]}
            return {"id": payload["id"], "result": result}, "session"

        broker = self.module.Cloud()
        with (
            patch.object(self.module, "_authorize", return_value="test"),
            patch.object(self.module, "_post", side_effect=respond),
        ):
            result = analyze(*broker.fetch())
        self.assertEqual(result["native"]["USD"]["total"], "40.00")
        self.assertEqual(result["native"]["USD"]["cash_pct"], "20.00")
        self.assertEqual(
            calls, ["get_account_list", "get_account_balance", "get_account_positions"]
        )
        self.assertNotIn("private-only", str(result))
        self.assertIsNone(broker._token)
        self.assertIsNone(broker._session)

    def test_invalid_cloud_shape_and_permission_stop_before_balance(self):
        for record in [{"account_type": "MARGIN"}, {"region": "us"}, {"account_id": None}]:
            single = {"account_type": "CASH", "region": "th", "account_id": "synthetic", **record}
            broker = self.module.Cloud()
            with (
                patch.object(broker, "connect"),
                patch.object(broker, "_read", return_value=[single]) as fetch,
            ):
                with self.assertRaises(InputError):
                    broker.fetch()
                self.assertEqual(fetch.call_count, 1)

    def test_unsupported_auth_response_has_no_network_retry(self):
        with self.assertRaises(InputError):
            self.module._post("https://invalid.example/mcp", {})

    def test_pkce_browser_return_binds_state_and_requests_only_account_read(self):
        import hashlib
        import base64
        import threading
        from urllib.parse import urlsplit, parse_qs
        from urllib.request import ProxyHandler, build_opener

        log = {}

        def register(url, payload, headers=None):
            if url == self.module.REGISTER:
                log["registration"] = payload
                return {"client_id": "sample-client"}, None
            self.assertEqual(url, self.module.TOKEN)
            log["exchange"] = payload
            return {
                "scope": "account:read",
                "access_token": "test-token",
                "token_type": "Bearer",
            }, None

        def visit(url, **opts):
            self.assertTrue(url.startswith(self.module.LOGIN + "?"))
            q = parse_qs(urlsplit(url).query)
            log["begin"] = q

            def callback():
                with build_opener(ProxyHandler({})).open(
                    q["redirect_uri"][0]
                    + "?"
                    + urlencode({"code": "test-code", "state": q["state"][0]}),
                    timeout=3,
                ) as f:
                    log["response"] = f.read()

            log["thread"] = threading.Thread(target=callback, daemon=True)
            log["thread"].start()
            return True

        with (
            patch.object(self.module, "_post", side_effect=register),
            patch.object(self.module.webbrowser, "open", side_effect=visit),
            patch("sys.stderr"),
        ):
            self.assertEqual(self.module._authorize(), "test-token")
        log["thread"].join(5)
        self.assertNotIn(b"test-code", log["response"])
        self.assertEqual(log["registration"]["scope"], "account:read")
        self.assertEqual(log["begin"]["scope"], ["account:read"])
        self.assertEqual(log["exchange"]["redirect_uri"], log["begin"]["redirect_uri"][0])
        self.assertEqual(log["exchange"]["code"], "test-code")
        expected = (
            base64.urlsafe_b64encode(
                hashlib.sha256(log["exchange"]["code_verifier"].encode()).digest()
            )
            .rstrip(b"=")
            .decode()
        )
        self.assertEqual(log["begin"]["code_challenge"], [expected])

    def test_no_requests_on_bad_account_scope(self):
        with (
            patch.object(
                self.module,
                "_post",
                return_value=({"client_id": "sample", "scope": "account:read order:write"}, None),
            ),
            patch.object(self.module.webbrowser, "open", return_value=False) as pop,
        ):
            with self.assertRaises(InputError):
                self.module._authorize()
            pop.assert_not_called()

    def test_optional_unchanged_scope_and_provider_read_bundle(self):
        token = {"access_token": "sample", "token_type": "Bearer"}
        self.assertEqual(self.module._bearer(token), "sample")
        self.assertEqual(
            self.module._bearer({**token, "scope": "account:read market:read order:read"}), "sample"
        )
        for scope in [
            "account:read order:write",
            "account:read instruction:all",
            "unknown",
            "order:read",
        ]:
            with self.assertRaises(InputError):
                self.module._bearer({**token, "scope": scope})

    def test_tool_payload_does_not_unwrap_truncated_lists(self):
        m = self.module
        self.assertEqual(
            m._extract({"structuredContent": {"data": {"accounts": [{"accountType": "CASH"}]}}}),
            [{"accountType": "CASH"}],
        )
        with self.assertRaises(InputError):
            m._extract({"structuredContent": {"data": {"positions": [], "has_more": True}}})
