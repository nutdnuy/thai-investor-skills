"""One-shot OAuth and MCP client for the documented Webull Cloud endpoint.

Keep authorization codes, PKCE verifiers and tokens in memory for one request.
No callback URLs, raw server messages or request headers go to stdout/stderr.
"""

import base64
from decimal import Decimal
import hashlib
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import secrets
import ssl
import sys
from time import monotonic
from urllib import error, parse, request
import webbrowser

from . import VERSION
from .csv_input import InputError
from .webull_bridge import _fields

API = "https://api.webull.com"
MCP = API + "/mcp"
LOGIN = "https://passport.webull.com/oauth2/ai-mcp-new/login"
AUTH = "https://u1suserauth.webullfintech.com/api/userauth/oauth"
REGISTER = AUTH + "/client/register"
TOKEN = AUTH + "/token/token"
SCOPE = "account:read"
TOOLS = ("get_account_list", "get_account_balance", "get_account_positions")
MAX_DATA = 4 * 1024 * 1024


class _NoRedirect(request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        raise InputError("WEBULL_CLOUD_REDIRECT")


def _decoded(data):
    try:
        return json.loads(data, object_pairs_hook=_fields, parse_float=Decimal)
    except (TypeError, ValueError, RecursionError):
        raise InputError("WEBULL_CLOUD_SHAPE") from None


def _sse_response(stream, request_id):
    """Read one complete, matching JSON-RPC event without waiting for EOF."""
    line = bytearray()
    event = bytearray()
    first = True
    after_cr = False
    remaining = MAX_DATA
    deadline = monotonic() + 25
    while chunk := stream.read1(min(8192, remaining + 1)):
        remaining -= len(chunk)
        if remaining < 0:
            raise InputError("WEBULL_INCOMPLETE")
        if monotonic() >= deadline:
            raise InputError("WEBULL_TIMEOUT")
        for byte in chunk:
            if after_cr and byte == 10:
                after_cr = False
                continue
            after_cr = byte == 13
            if byte not in (10, 13):
                line.append(byte)
                continue
            if first:
                line = line.removeprefix(b"\xef\xbb\xbf")
                first = False
            if line:
                field, _, value = line.partition(b":")
                if field == b"data":
                    event.extend(value.removeprefix(b" "))
                    event.append(10)
                line.clear()
                continue
            if event.strip():
                item = _decoded(event)
                if isinstance(item, dict) and "id" in item and item["id"] == request_id:
                    return item
            event.clear()
    raise InputError("WEBULL_CLOUD_SHAPE")


def _post(url, payload, headers=None):
    if url not in (MCP, REGISTER, TOKEN):
        raise InputError("WEBULL_DENIED")
    form = url == TOKEN
    content = (parse.urlencode(payload) if form else json.dumps(payload)).encode()
    h = {
        "Content-Type": "application/x-www-form-urlencoded" if form else "application/json",
        "Accept": "application/json, text/event-stream" if url == MCP else "application/json",
    }
    if url == MCP:
        h.update(headers or {})
    req = request.Request(url, data=content, headers=h, method="POST")
    opener = request.build_opener(
        request.ProxyHandler({}),
        _NoRedirect(),
        request.HTTPSHandler(context=ssl.create_default_context()),
    )
    try:
        with opener.open(req, timeout=25) as r:
            session = r.headers.get("Mcp-Session-Id")
            if r.status == 202:
                return {}, session
            if r.headers.get_content_type() == "text/event-stream":
                return _sse_response(r, payload.get("id")), session
            body = r.read(MAX_DATA + 1)
            if len(body) > MAX_DATA:
                raise InputError("WEBULL_INCOMPLETE")
            return (_decoded(body) if body.strip() else {}), session
    except error.HTTPError as exc:
        prefix = {REGISTER: "REGISTER", TOKEN: "TOKEN", MCP: "API"}[url]
        raise InputError(f"WEBULL_CLOUD_{prefix}_{exc.code}") from None
    except (OSError, ValueError, TimeoutError):
        raise InputError("WEBULL_CLOUD_NETWORK") from None


def _callback(path, state):
    url = parse.urlsplit(path)
    pairs = parse.parse_qs(url.query, keep_blank_values=True)
    if (
        url.path != "/cb"
        or url.netloc
        or url.scheme
        or pairs.get("state") != [state]
        or ("iss" in pairs and pairs["iss"] != [API])
        or "error" in pairs
    ):
        raise InputError("WEBULL_CLOUD_DECLINED")
    code = pairs.get("code", [])
    if len(code) != 1 or not code[0]:
        raise InputError("WEBULL_CLOUD_DECLINED")
    return code[0]


def _validate_scope(raw, stage):
    """Request only account:read. Reject writes and unknown grants at both boundaries."""

    def denied(code):
        exc = InputError(code)
        exc.stage = stage
        raise exc

    # Keep the provider's raw response out of both exceptions and output.
    if not isinstance(raw, str):
        denied("WEBULL_CLOUD_SCOPE")
    granted = set(raw.replace(",", " ").split())
    if granted.intersection({"order:write", "instruction:all"}):
        denied("WEBULL_CLOUD_WRITE_SCOPE")
    if SCOPE not in granted or not granted.issubset(
        {SCOPE, "market:read", "order:read", "instrument:read"}
    ):
        denied("WEBULL_CLOUD_SCOPE")


def _bearer(grant):
    if not isinstance(grant, dict) or "error" in grant:
        raise InputError("WEBULL_CLOUD_TOKEN")
    # Section 5.1 of RFC 6749 permits omission only for an unchanged scope.
    _validate_scope(grant.get("scope", SCOPE), "token")
    token = grant.get("access_token")
    if (
        str(grant.get("token_type")).lower() != "bearer"
        or not isinstance(token, str)
        or not token
        or not token.isprintable()
    ):
        raise InputError("WEBULL_CLOUD_TOKEN")
    return token


def _authorize():
    state = secrets.token_urlsafe(32)
    verifier = secrets.token_urlsafe(64)
    challenge = (
        base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
    )
    code = None

    class LocalServer(HTTPServer):
        def get_request(self):
            connection, address = super().get_request()
            connection.settimeout(2)
            return connection, address

        def handle_error(self, request, client_address):
            # Never send sensitive callback paths to a terminal traceback.
            pass

    class ReturnHandler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            nonlocal code
            if self.headers.get("Host") != address or not self.path.startswith("/cb?"):
                self.send_error(404)
                return
            try:
                code = _callback(self.path, state)
            except InputError:
                if parse.parse_qs(parse.urlsplit(self.path).query).get("state") == [state]:
                    code = False
            self.send_response(200 if code else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.send_header("Cache-Control", "no-store")
            self.send_header("Referrer-Policy", "no-referrer")
            self.end_headers()
            msg = (
                "Webull authorization received. Return to your terminal."
                if code
                else "Authorization not accepted."
            )
            self.wfile.write(msg.encode())

    try:
        with LocalServer(("127.0.0.1", 0), ReturnHandler) as listener:
            address = f"127.0.0.1:{listener.server_port}"
            callback = "http://" + address + "/cb"
            registration, _ = _post(
                REGISTER,
                {
                    "client_name": "Thai Portfolio Review",
                    "redirect_uris": [callback],
                    "grant_types": ["authorization_code"],
                    "response_types": ["code"],
                    "token_endpoint_auth_method": "none",
                    "scope": SCOPE,
                },
            )
            client = registration.get("client_id") if isinstance(registration, dict) else None
            if not isinstance(client, str) or not client:
                raise InputError("WEBULL_CLOUD_REGISTRATION")
            _validate_scope(registration.get("scope", SCOPE), "registration")
            if registration.get("redirect_uris", [callback]) != [callback]:
                raise InputError("WEBULL_CLOUD_REDIRECT")
            query = {
                "client_id": client,
                "response_type": "code",
                "redirect_uri": callback,
                "scope": SCOPE,
                "state": state,
                "code_challenge": challenge,
                "code_challenge_method": "S256",
                "resource": API,
            }
            if not webbrowser.open(LOGIN + "?" + parse.urlencode(query), new=2):
                raise InputError("WEBULL_CLOUD_BROWSER")
            print(
                "Webull OAuth opened. Choose a TH cash account and Non-Trading access only.",
                file=sys.stderr,
                flush=True,
            )
            deadline = monotonic() + 300
            while code is None and monotonic() < deadline:
                listener.timeout = 2
                listener.handle_request()
            if not code:
                raise InputError(
                    "WEBULL_CLOUD_TIMEOUT" if code is None else "WEBULL_CLOUD_DECLINED"
                )
    except (OSError, webbrowser.Error):
        raise InputError("WEBULL_CLOUD_LOOPBACK") from None
    grant, _ = _post(
        TOKEN,
        {
            "client_id": client,
            "code": code,
            "code_verifier": verifier,
            "redirect_uri": callback,
            "grant_type": "authorization_code",
            "resource": API,
        },
    )
    return _bearer(grant)


def _extract(result):
    if not isinstance(result, dict) or result.get("isError"):
        raise InputError("WEBULL_CLOUD_TOOL_ERROR")
    if result.get("structuredContent") is not None:
        obj = result["structuredContent"]
    else:
        content = result.get("content")
        if (
            not isinstance(content, list)
            or len(content) != 1
            or not isinstance(content[0], dict)
            or content[0].get("type") != "text"
        ):
            raise InputError("WEBULL_CLOUD_SHAPE")
        obj = _decoded(content[0].get("text"))
    if not isinstance(obj, (list, dict)):
        raise InputError("WEBULL_CLOUD_SHAPE")
    for _ in range(4):
        if not isinstance(obj, dict):
            break
        if any(
            obj.get(k)
            for k in (
                "has_more",
                "hasMore",
                "hasNext",
                "has_next",
                "next_cursor",
                "nextCursor",
                "nextPage",
                "pagination_key",
            )
        ):
            raise InputError("WEBULL_INCOMPLETE")
        if obj.get("error") or obj.get("error_code") or obj.get("success") is False:
            raise InputError("WEBULL_CLOUD_TOOL_ERROR")
        nested = [
            k
            for k in (
                "result",
                "data",
                "accounts",
                "positions",
                "items",
                "accountList",
                "positionList",
            )
            if isinstance(obj.get(k), (list, dict))
        ]
        if len(nested) != 1:
            break
        obj = obj[nested[0]]
    return obj


def _canonical(row):
    if not isinstance(row, dict):
        raise InputError("WEBULL_CLOUD_SHAPE")
    for name, alias in (
        ("account_id", "accountId"),
        ("account_type", "accountType"),
        ("instrument_type", "instrumentType"),
        ("last_price", "lastPrice"),
        ("account_currency_assets", "accountCurrencyAssets"),
        ("cash_balance", "cashBalance"),
        ("market_value", "marketValue"),
    ):
        if alias in row:
            if name in row and row[name] != row[alias]:
                raise InputError("WEBULL_CLOUD_SHAPE")
            row[name] = row[alias]
    return row


class Cloud:
    def __init__(self):
        self._token = None
        self._session = None
        self._seq = 0
        self._tools = {}
        self._stage = "authorization"

    def _rpc(self, method, params, notification=False):
        if not self._token:
            raise InputError("WEBULL_CLOUD_TOKEN")
        payload = {"jsonrpc": "2.0", "method": method, "params": params}
        if not notification:
            self._seq += 1
            payload["id"] = self._seq
        headers = {"Authorization": "Bearer " + self._token}
        if self._session:
            headers["Mcp-Session-Id"] = self._session
        if method != "initialize":
            headers["MCP-Protocol-Version"] = self.protocol
        response, session = _post(MCP, payload, headers)
        if method == "initialize":
            self._session = session
        if notification:
            return {}
        if (
            not isinstance(response, dict)
            or response.get("id") != self._seq
            or not isinstance(response.get("result"), dict)
        ):
            raise InputError("WEBULL_CLOUD_PROTOCOL")
        return response["result"]

    def connect(self):
        self._stage = "authorization"
        self._token = _authorize()
        self._stage = "initialize"
        result = self._rpc(
            "initialize",
            {
                "protocolVersion": "2025-06-18",
                "capabilities": {},
                "clientInfo": {"name": "thai-portfolio-review", "version": VERSION},
            },
        )
        self.protocol = result.get("protocolVersion")
        if self.protocol not in ("2025-03-26", "2025-06-18", "2025-11-25"):
            raise InputError("WEBULL_CLOUD_PROTOCOL")
        self._rpc("notifications/initialized", {}, True)
        self._stage = "discovery"
        self._tools = {}
        selected = {}
        seen = set()
        params = {}
        for _ in range(32):
            page = self._rpc("tools/list", params)
            tools = page.get("tools")
            if not isinstance(tools, list):
                raise InputError("WEBULL_CLOUD_TOOLS")
            for tool in tools:
                if not isinstance(tool, dict) or tool.get("name") not in TOOLS:
                    continue
                name = tool["name"]
                schema = tool.get("inputSchema", {})
                if name in selected or not isinstance(schema, dict):
                    raise InputError("WEBULL_CLOUD_TOOLS")
                selected[name] = schema
            cursor = page.get("nextCursor")
            if cursor is None:
                break
            if not isinstance(cursor, str) or not cursor or cursor in seen:
                raise InputError("WEBULL_INCOMPLETE")
            seen.add(cursor)
            params = {"cursor": cursor}
        else:
            raise InputError("WEBULL_INCOMPLETE")
        if len(selected) != len(TOOLS):
            raise InputError("WEBULL_CLOUD_TOOLS")
        self._tools = selected

    def call(self, name, arguments):
        if name not in TOOLS or name not in self._tools:
            raise InputError("WEBULL_DENIED")
        return _extract(self._rpc("tools/call", {"name": name, "arguments": arguments}))

    def _read(self, name, ident=None):
        schema = self._tools[name]
        args = {}
        if ident:
            props = schema.get("properties", {})
            param = next((key for key in ("account_id", "accountId") if key in props), None)
            if param:
                args[param] = ident
            elif schema.get("type") != "object" or props or "properties" not in schema:
                # Only a declared no-argument tool may use the single authorized
                # account implicitly. fetch() verifies that single account first.
                raise InputError("WEBULL_CLOUD_SHAPE")
        if not set(schema.get("required", [])).issubset(args):
            raise InputError("WEBULL_CLOUD_SHAPE")
        return self.call(name, args)

    def fetch(self):
        try:
            self.connect()
            self._stage = "account_list"
            listing = self._read(TOOLS[0])
            if (
                not isinstance(listing, list)
                or len(listing) != 1
                or not isinstance(listing[0], dict)
            ):
                raise InputError("WEBULL_CLOUD_ONE_ACCOUNT")
            record = _canonical(listing[0])
            regions = [record[key] for key in ("region", "region_id", "regionId") if key in record]
            if record.get("account_type") != "CASH" or any(
                str(value).lower() != "th" for value in regions
            ):
                raise InputError("WEBULL_CASH_ONLY")
            ident = record.get("account_id")
            if not isinstance(ident, str) or not ident:
                raise InputError("WEBULL_CLOUD_SHAPE")
            self._stage = "balance"
            balance = _canonical(self._read(TOOLS[1], ident))
            if isinstance(balance.get("account_currency_assets"), list):
                balance["account_currency_assets"] = [
                    _canonical(item) for item in balance["account_currency_assets"]
                ]
            self._stage = "positions"
            positions = self._read(TOOLS[2], ident)
            if isinstance(positions, list):
                positions = [_canonical(item) for item in positions]
            if (
                not isinstance(balance, dict)
                or balance.get("account_id", ident) != ident
                or not isinstance(positions, list)
                or any(
                    not isinstance(x, dict) or x.get("account_id", ident) != ident
                    for x in positions
                )
            ):
                raise InputError("WEBULL_ACCOUNT_MISMATCH")
            return balance, positions
        except InputError as exc:
            if not hasattr(exc, "stage"):
                exc.stage = self._stage
            raise
        except (ValueError, TypeError, KeyError, AttributeError, UnicodeError, RecursionError):
            exc = InputError("WEBULL_CLOUD_SHAPE")
            exc.stage = self._stage
            raise exc from None
        finally:
            self._token = None
            self._session = None
