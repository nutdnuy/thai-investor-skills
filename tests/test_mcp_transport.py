"""Synthetic wire tests. Never open a browser, a network connection or a real account."""

from email.message import Message
import io
import unittest
from unittest.mock import patch

from review_core import webull_cloud as cloud
from review_core.csv_input import InputError


class EventStream(io.BytesIO):
    status = 200

    def __init__(self, body):
        super().__init__(body)
        self.headers = Message()
        self.headers["Content-Type"] = "text/event-stream; charset=utf-8"
        self.headers["Mcp-Session-Id"] = "synthetic"

    def read1(self, n=-1):
        # Fragment the BOM, field names, delimiters and UTF-8 characters.
        return super().read1(min(n, 2))


class TransportTests(unittest.TestCase):
    def receive(self, body):
        with patch.object(cloud.request, "build_opener") as opener:
            opener.return_value.open.return_value = EventStream(body)
            return cloud._post(cloud.MCP, {"id": 7, "method": "tools/list"})

    def test_sse_frames_before_decoding(self):
        for end in ["\n", "\r\n", "\r"]:
            with self.subTest(end=end):
                lines = [
                    "\ufeff: hello",
                    "id: 1",
                    "data:",
                    "",
                    'data: {"method":"notifications/progress"}',
                    "",
                    'data: {"id":6,"result":{}}',
                    "",
                    "event: message",
                    'data:{"jsonrpc":"2.0",',
                    ": ping",
                    'data: "id":7,"result":{"label":"หุ้น"}}',
                    "",
                    "",
                ]
                reply, session = self.receive(end.join(lines).encode())
                self.assertEqual(reply["result"], {"label": "หุ้น"})
                self.assertEqual(session, "synthetic")

    def test_discard_event_truncated_before_terminator(self):
        with self.assertRaises(InputError):
            self.receive(b'data: {"id":7,"result":{}}\n')

    def test_limit_includes_comments_and_partial_lines(self):
        with patch.object(cloud, "MAX_DATA", 32), self.assertRaises(InputError) as error:
            self.receive(b":ping\n" * 5 + b"data: " + b"x" * 80)
        self.assertEqual(error.exception.code, "WEBULL_INCOMPLETE")

    def discover(self, pages):
        self.client = cloud.Cloud()
        self.params = []

        def rpc(method, params, notification=False):
            if method == "initialize":
                return {"protocolVersion": "2025-06-18"}
            if method == "notifications/initialized":
                return {}
            self.assertEqual(method, "tools/list")
            self.params.append(params.copy())
            return pages[len(self.params) - 1]

        with (
            patch.object(cloud, "_authorize", return_value="synthetic"),
            patch.object(self.client, "_rpc", side_effect=rpc),
        ):
            self.client.connect()

    def test_tools_span_multiple_pages_with_opaque_cursors(self):
        selected = [{"name": name, "inputSchema": {}} for name in cloud.TOOLS]
        self.discover(
            [
                {"tools": [{"name": "create_watchlist"}], "nextCursor": "opaque/+=="},
                {"tools": selected[:1], "nextCursor": "B"},
                {"tools": selected[1:]},
            ]
        )
        self.assertEqual(self.params, [{}, {"cursor": "opaque/+=="}, {"cursor": "B"}])
        self.assertEqual(set(self.client._tools), set(cloud.TOOLS))

    def test_repeated_cursor_or_invalid_page_aborts_discovery(self):
        for cursor in ("same", 9, {"bad": True}):
            with self.subTest(cursor=cursor):
                with self.assertRaises(InputError):
                    self.discover(
                        [
                            {"tools": [], "nextCursor": "same"},
                            {"tools": [{"name": n} for n in cloud.TOOLS], "nextCursor": cursor},
                        ]
                    )
                self.assertEqual(len(self.params), 2)
                self.assertFalse(self.client._tools)

    def test_bounded_tool_discovery(self):
        pages = [{"tools": [], "nextCursor": str(i)} for i in range(1000)]
        with self.assertRaises(InputError):
            self.discover(pages)
        self.assertTrue(1 < len(self.params) < len(pages))
