"""One short-lived, local browser decision. The URL and form token stay out of stdout."""

from html import escape
from http.server import BaseHTTPRequestHandler, HTTPServer
import os
from pathlib import Path
import secrets
import time
from urllib.parse import parse_qs
import subprocess
import sys

from .broker_common import BrokerError


def _number(raw, places=0):
    whole, _, fraction = raw.partition(".")
    fraction = fraction.rstrip("0").ljust(places, "0")
    return f"{int(whole):,}" + ("." + fraction if fraction else "")


def render(order, token):
    template = Path(__file__).with_name("confirm.html").read_text(encoding="utf-8")
    volume = order["limit_unit"] in ("LOTS", "CONTRACTS")
    market = order["market"] or {"webull": "US", "mt5": "MT5"}.get(
        order["broker"], "Digital Assets"
    )
    names = {
        "bitkub": "Bitkub",
        "innovestx": "InnovestX",
        "mt5": "MetaTrader 5",
        "settrade": "Settrade",
        "webull": "Webull Thailand",
    }
    values = {
        "route": "ส่งคำสั่งจริง" if order["route"] == "live" else "ส่งเข้าระบบทดสอบ",
        "side": "ซื้อ" if order["side"] == "BUY" else "ขาย",
        "broker": names[order["broker"]],
        "market": market.upper(),
        "position": order["position"] or "",
        "account": order["account_ref"],
        "symbol": order["symbol"],
        "duration": "ตามเงื่อนไขตลาด" if order["broker"] == "bitkub" else order["duration"],
        "price": _number(order["price"], 2),
        "currency": order["price_unit"],
        "quantity": _number(order["quantity"]),
        "unit": order["unit"],
        "quantity_label": "งบซื้อ" if order["unit"] == "THB" else "จำนวน",
        "measure": _number(order["limit_measure"], 0 if volume else 2),
        "measure_unit": order["limit_unit"],
        "measure_label": "ขนาดคำสั่ง" if volume else "มูลค่าที่ราคา Limit ก่อนค่าธรรมเนียม",
        "warning": "ตรวจขนาดสัญญาและมาร์จินที่โบรกเกอร์ก่อนส่ง จำนวนนี้ไม่บอกมูลค่าความเสี่ยง"
        if volume
        else "ราคาจับคู่อาจดีกว่าราคาที่กำหนด ตรวจยอดและค่าธรรมเนียมกับผู้ให้บริการ",
        "token": token,
    }
    for name, value in values.items():
        template = template.replace("{{" + name + "}}", escape(value))
    return template.encode()


class ApprovalPage(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _reply(self, code, body=b""):
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header(
            "Content-Security-Policy",
            "default-src 'none'; style-src 'unsafe-inline'; frame-ancestors 'none'; "
            "form-action 'self'; base-uri 'none'",
        )
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "same-origin")
        self.end_headers()
        self.wfile.write(body)

    def _valid(self):
        return (
            self.headers.get_all("Host") == [self.server.host]
            and self.path == self.server.path
            and self.server.decision is None
            and time.monotonic() < self.server.until
        )

    def do_GET(self):
        if self._valid():
            return self._reply(200, self.server.page)
        self._reply(404)

    def do_POST(self):
        if (
            not self._valid()
            or self.headers.get_all("Origin") != ["http://" + self.server.host]
            or self.headers.get_content_type() != "application/x-www-form-urlencoded"
            or self.headers.get("Transfer-Encoding")
        ):
            return self._reply(403)
        try:
            size = int(self.headers["Content-Length"])
            if not 0 < size <= 1024:
                raise ValueError
            form = parse_qs(
                self.rfile.read(size).decode("ascii"), strict_parsing=True, max_num_fields=3
            )
        except (TypeError, ValueError):
            return self._reply(400)
        if form.get("token") != [self.server.token] or not self._valid():
            return self._reply(403)
        approved = form.get("decision") == ["approve"] and form.get("symbol") == [
            self.server.symbol
        ]
        self.server.decision = approved
        message = (
            "ยืนยันแล้ว กลับไปตรวจผลการส่งคำสั่งในแอปและที่โบรกเกอร์ ห้ามส่งซ้ำ"
            if approved
            else "ยกเลิกแล้ว ไม่มีการส่งคำสั่ง"
        )
        self._reply(
            200,
            (
                '<!doctype html><html lang="th"><meta charset="utf-8">'
                "<title>Thai Investor</title><p>" + message + "</p></html>"
            ).encode(),
        )


class LocalServer(HTTPServer):
    # Avoid blocking on an idle browser connection or logging a callback URL.
    def get_request(self):
        sock, address = super().get_request()
        sock.settimeout(2)
        return sock, address

    def handle_error(self, request, client_address):
        self.decision = False


def _open_browser(url):
    # Avoid sharing broker credentials, shell overrides or a URL argument with
    # the launcher. The browser itself will see the ephemeral loopback URL.
    allow = {
        "HOME",
        "USER",
        "LOGNAME",
        "LANG",
        "TMPDIR",
        "DISPLAY",
        "WAYLAND_DISPLAY",
        "XDG_RUNTIME_DIR",
        "XDG_CURRENT_DESKTOP",
        "DBUS_SESSION_BUS_ADDRESS",
        "SYSTEMROOT",
        "USERPROFILE",
        "LOCALAPPDATA",
        "APPDATA",
        "TEMP",
        "TMP",
    }
    clean = {k: v for k, v in os.environ.items() if k.upper() in allow}
    clean["PATH"] = os.defpath
    code = "import sys,webbrowser; sys.exit(0 if webbrowser.open(sys.stdin.read(),new=1) else 1)"
    result = subprocess.run(
        [sys.executable, "-I", "-c", code],
        input=url.encode(),
        env=clean,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        timeout=15,
    )
    return result.returncode == 0


def confirm(order, expires_at):
    try:
        with LocalServer(("127.0.0.1", 0), ApprovalPage) as server:
            server.host = "127.0.0.1:" + str(server.server_port)
            server.path = "/" + secrets.token_urlsafe(32)
            server.token = secrets.token_urlsafe(32)
            server.symbol = order["symbol"]
            server.page = render(order, server.token)
            server.decision = None
            server.timeout = 0.25
            server.until = time.monotonic() + min(120, expires_at - time.time())
            if not _open_browser("http://" + server.host + server.path):
                raise BrokerError("BROWSER_UNAVAILABLE")
            while server.decision is None and time.monotonic() < server.until:
                server.handle_request()
            if server.decision is not True or time.monotonic() >= server.until:
                raise BrokerError("APPROVAL_CANCELLED")
    except (OSError, subprocess.SubprocessError, KeyboardInterrupt):
        raise BrokerError("APPROVAL_UNAVAILABLE") from None
