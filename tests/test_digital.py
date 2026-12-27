"""Offline contract tests for signed REST reads and limit orders."""

from decimal import Decimal
import hmac
import json
import unittest
from unittest.mock import Mock, patch

from invest_core import digital
from invest_core.broker_common import BrokerError


BITKUB = {"BITKUB_API_KEY": "test-key", "BITKUB_API_SECRET": "test-secret"}
INVX = {"INNOVESTX_API_KEY": "test-key", "INNOVESTX_API_SECRET": "test-secret"}
BUY = {"symbol": "BTC_THB", "side": "BUY", "quantity": "1000.00", "price": "1234567.80"}
SELL = {**BUY, "side": "SELL", "quantity": "0.00123450"}
CLOCK = 1701251212273


def response(payload, status=200):
    result = Mock(status=status)
    result.read.return_value = (
        payload if isinstance(payload, bytes) else json.dumps(payload).encode()
    )
    return result


class DigitalTests(unittest.TestCase):
    def setUp(self):
        transport = patch.object(digital, "HTTPSConnection")
        self.https = transport.start()
        self.addCleanup(transport.stop)
        self.conn = self.https.return_value

    def assert_request(self, host, method, path, body=b""):
        self.assertEqual(self.https.call_args.args[0], host)
        self.assertGreater(self.https.call_args.kwargs["timeout"], 0)
        req = self.conn.request.call_args
        self.assertEqual(req.args, (method, path))
        self.assertEqual(req.kwargs["body"], body or None)
        headers = req.kwargs["headers"]
        self.assertEqual(headers["Content-Type"], "application/json")
        self.assertNotIn("test-secret", str(headers))
        if host == "api.bitkub.com":
            self.assertEqual(headers["X-BTK-APIKEY"], "test-key")
            self.assertEqual(headers["X-BTK-TIMESTAMP"], str(CLOCK))
            prefix = f"{CLOCK}{method}{path}"
            signature = headers["X-BTK-SIGN"]
        else:
            self.assertEqual(headers["X-INVX-APIKEY"], "test-key")
            uid = headers["X-INVX-REQUEST-UID"]
            timestamp = headers["X-INVX-TIMESTAMP"]
            self.assertEqual(len(uid), 36)
            self.assertRegex(timestamp, r"^[0-9]{13}$")
            prefix = f"test-key{method}{host}{path}application/json{uid}{timestamp}"
            signature = headers["X-INVX-SIGNATURE"]
        self.assertEqual(
            signature, hmac.digest(b"test-secret", prefix.encode() + body, "sha256").hex()
        )

    def test_bitkub_v4_funding_total_already_includes_reserved(self):
        self.conn.getresponse.side_effect = [
            response(CLOCK),
            response(
                {
                    "code": "0",
                    "data": [
                        {"currency": "THB", "total": "100", "available": "80", "reserved": "20"},
                        {"currency": "BTC", "total": "0.00000001"},
                        {"currency": "ETH", "total": "0"},
                    ],
                }
            ),
        ]
        self.assertEqual(
            digital.bitkub(BITKUB),
            [
                {"symbol": "THB", "kind": "cash", "quantity": "100"},
                {"symbol": "BTC", "kind": "asset", "quantity": "0.00000001"},
            ],
        )
        clock = self.conn.request.call_args_list[0]
        self.assertEqual(clock.args, ("GET", "/api/v3/servertime"))
        self.assertNotIn("test-key", str(clock))
        self.assert_request("api.bitkub.com", "GET", "/api/v4/wallet/balances")

    def test_innovestx_balance_excludes_extra_holds_and_pending_deposits(self):
        self.conn.getresponse.return_value = response(
            {
                "code": "0000",
                "data": [
                    {"product": "ETH", "amount": "0.125", "hold": "0.01", "pendingDeposits": "5"},
                ],
            }
        )
        self.assertEqual(
            digital.innovestx(INVX), [{"symbol": "ETH", "kind": "asset", "quantity": "0.125"}]
        )
        self.assert_request(
            "api.innovestxonline.com", "GET", "/api/v1/digital-asset/account/balance/inquiry"
        )

    def test_bitkub_buy_spends_thb_sell_uses_coin_units(self):
        for order, side, quantity in [(BUY, "bid", "1000"), (SELL, "ask", "0.0012345")]:
            with self.subTest(side=side):
                self.conn.getresponse.side_effect = [
                    response(CLOCK),
                    response({"error": 0, "result": {"id": "12"}}),
                ]
                self.assertEqual(digital.bitkub_order(BITKUB, order), "accepted")
                body = self.conn.request.call_args.kwargs["body"]
                self.assertEqual(
                    json.loads(body, parse_float=Decimal),
                    {
                        "sym": "btc_thb",
                        "amt": Decimal(quantity),
                        "rat": Decimal("1234567.8"),
                        "typ": "limit",
                    },
                )
                self.assertNotIn(b"1000.00", body)
                self.assertNotIn(b"1234567.80", body)
                self.assert_request("api.bitkub.com", "POST", "/api/v3/market/place-" + side, body)

    def test_innovestx_limit_quantity_and_price_are_json_numbers(self):
        for side, flag in [("BUY", 0), ("SELL", 1)]:
            with self.subTest(side=side):
                self.conn.getresponse.return_value = response(
                    {"code": "0000", "data": {"orderId": 1}}
                )
                self.assertEqual(digital.innovestx_order(INVX, {**SELL, "side": side}), "accepted")
                body = self.conn.request.call_args.kwargs["body"]
                self.assertEqual(
                    json.loads(body, parse_float=Decimal),
                    {
                        "symbol": "BTCTHB",
                        "side": flag,
                        "quantity": Decimal("0.0012345"),
                        "limitPrice": Decimal("1234567.8"),
                        "orderType": 2,
                        "timeInForce": 1,
                    },
                )
                self.assert_request(
                    "api.innovestxonline.com", "POST", "/api/v1/digital-asset/order/send", body
                )

    def test_fail_closed_before_network(self):
        for env in ({}, {"BITKUB_API_KEY": "test-key"}, {**BITKUB, "BITKUB_API_KEY": "key\n"}):
            with self.assertRaises(BrokerError):
                digital.bitkub(env)
        for invalid in (
            {"side": "HOLD"},
            {"symbol": 'ABC"THB'},
            {"price": "0"},
            {"quantity": "-0.2"},
            {"price": "NaN"},
            {"quantity": "1e3"},
        ):
            with self.subTest(invalid=invalid), self.assertRaises(BrokerError):
                digital.innovestx_order(INVX, {**BUY, **invalid})
        self.https.assert_not_called()

    def test_malformed_or_rejected_reads_return_no_partial_rows_or_raw_text(self):
        valid = {"product": "BTC", "amount": "1"}
        for payload in (
            {"code": "4002", "message": "private", "data": []},
            {"code": "0000", "data": [valid, valid]},
            {"code": "0000", "data": [valid, {"product": "ETH", "amount": "NaN"}]},
            {"code": "0000", "data": [{"product": "private\n", "amount": "7"}]},
            {"code": "0000", "data": {}},
            b'{"code":"4002","code":"0000","data":[]}',
            b"private",
        ):
            self.conn.getresponse.return_value = response(payload)
            with self.subTest(payload=payload), self.assertRaises(BrokerError) as err:
                digital.innovestx(INVX)
            self.assertNotIn("private", str(err.exception))

    def test_read_redirect_and_bad_clock_do_not_send_signed_request(self):
        for bad_clock in (response(CLOCK, 302), response("invalid")):
            self.conn.reset_mock()
            self.conn.getresponse.return_value = bad_clock
            with self.assertRaises(BrokerError):
                digital.bitkub_order(BITKUB, BUY)
            self.conn.request.assert_called_once()
            self.assertNotIn("test-key", str(self.conn.request.call_args))

    def test_unknown_outcome_never_retries_and_never_leaks(self):
        for reply in (
            TimeoutError("test-secret"),
            KeyboardInterrupt(),
            response({}, 302),
            response(b"private", 500),
            response({"code": "0000", "data": {"orderId": 0}}),
            response({"code": "9999", "message": "private"}),
            response({"code": "0000", "data": {"orderId": 1}}, 503),
            response(b"x" * 1_100_000),
        ):
            self.conn.reset_mock()
            self.conn.getresponse.side_effect = [reply]
            with self.assertRaisesRegex(BrokerError, "^ORDER_OUTCOME_UNKNOWN$"):
                digital.innovestx_order(INVX, SELL)
            self.conn.request.assert_called_once()
            self.conn.close.assert_called_once()

    def test_rejections_are_distinct_from_server_errors(self):
        self.conn.getresponse.return_value = response({"code": "4001"}, 400)
        with self.assertRaisesRegex(BrokerError, "^ORDER_REJECTED$"):
            digital.innovestx_order(INVX, SELL)
        for code, outcome in [
            (18, "ORDER_REJECTED"),
            (90, "ORDER_OUTCOME_UNKNOWN"),
            (0, "ORDER_OUTCOME_UNKNOWN"),
            (False, "ORDER_OUTCOME_UNKNOWN"),
        ]:
            self.conn.getresponse.side_effect = [response(CLOCK), response({"error": code})]
            with self.subTest(code=code), self.assertRaisesRegex(BrokerError, f"^{outcome}$"):
                digital.bitkub_order(BITKUB, SELL)
