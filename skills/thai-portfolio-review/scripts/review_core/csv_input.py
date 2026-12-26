"""Bounded local reads and typed CSV parsing for portfolio review.

Each CSV record must occupy one physical line. This permits inspecting just
the header and preserves source line numbers in every validation error.
"""

import csv
import io
import os
import re
import stat
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path


MAX_BYTES = 4 * 1024 * 1024
MAX_HEADER = 8192
MAX_ROWS = 20_000
BANGKOK = timezone(timedelta(hours=7))
POSITIONS = (
    "as_of",
    "account_alias",
    "market",
    "asset_id",
    "quantity",
    "price",
    "currency",
    "fx_to_thb",
)
FLOWS = ("at", "account_alias", "flow_id", "kind", "amount", "currency")
MARKETS = {"TH", "US", "CASH", "SET", "MAI", "NYSE", "NASDAQ", "AMEX"}
HEADERS = {
    **{key: key for key in POSITIONS + FLOWS},
    "วันเวลา": "as_of",
    "เวลาอ้างอิง": "as_of",
    "ชื่อแทนบัญชี": "account_alias",
    "ตลาด": "market",
    "รหัสสินทรัพย์": "asset_id",
    "จำนวน": "quantity",
    "ราคาต่อหน่วย": "price",
    "ราคา": "price",
    "สกุลเงิน": "currency",
    "บาทต่อหน่วยสกุลเงิน": "fx_to_thb",
    "เวลาโอน": "at",
    "รหัสรายการ": "flow_id",
    "ประเภทรายการ": "kind",
    "จำนวนเงิน": "amount",
    "symbol": "asset_id",
    "ticker": "asset_id",
    "qty": "quantity",
    "unit_price": "price",
}
TIMESTAMP = re.compile(
    r"[12][0-9]{3}-[0-9]{2}-[0-9]{2}[T ][0-9]{2}:[0-9]{2}"
    r"(?::[0-9]{2}(?:\.[0-9]{1,6})?)?(?:Z|[+-](?:(?:0[0-9]|1[0-3]):[0-5][0-9]|14:00))"
)
NUMBER = re.compile(
    r"(?:(?:[0-9]{1,12}|[0-9]{1,3}(?:,[0-9]{3}){1,3})(?:\.[0-9]{1,12})?|\.[0-9]{1,12})"
)
IDENTIFIER = re.compile(r"[A-Za-z0-9ก-ฮ][A-Za-z0-9ก-๙._&-]{0,47}")
SECRET_PREFIX = re.compile(
    r"(?:api[_-]?key|secret|password|token)[_-]|(?:sk-|gh[pousr]_).{12,}", re.I
)
PRIVATE_FILE = re.compile(
    r"(?:^|[._ -])(?:env|auth|api[ _-]?keys?|tokens?|passwords?|secrets?|credentials?)(?:[._ -]|$)",
    re.I,
)


class InputError(Exception):
    """Structured failure with no raw paths, input text or unknown field names."""

    def __init__(self, code: str, row: int | None = None, field: str | None = None):
        self.code = code
        self.row = row
        self.field = field
        super().__init__(code)


def _read(path, extension, *, header_only=False):
    try:
        raw = os.fspath(path)
        if raw.startswith(("//", "\\\\")) or "://" in raw:
            raise InputError("UNSAFE_PATH")
        file = Path(raw).absolute()
        if file.suffix.lower() != extension or PRIVATE_FILE.search(file.name):
            raise InputError("UNSAFE_PATH")
        # macOS exposes these standard temporary directories as system links.
        if sys.platform == "darwin" and file.parts[1:2] in (("tmp",), ("var",)):
            file = Path("/private", *file.parts[1:])
        if file.resolve(strict=True) != Path(os.path.abspath(file)):
            raise InputError("UNSAFE_PATH")
        original = file.lstat()
        if not stat.S_ISREG(original.st_mode):
            raise InputError("UNSAFE_PATH")
        flags = getattr(os, "O_NOFOLLOW", 0) | getattr(os, "O_NONBLOCK", 0)
        with open(file, "rb", buffering=0, opener=lambda p, f: os.open(p, f | flags)) as stream:
            current = os.fstat(stream.fileno())
            if not os.path.samestat(original, current) or not stat.S_ISREG(current.st_mode):
                raise InputError("UNSAFE_PATH")
            if current.st_size > MAX_BYTES:
                raise InputError("INPUT_TOO_LARGE")
            if header_only:
                data = stream.readline(MAX_HEADER + 1)
            else:
                data = stream.read(MAX_BYTES + 1)
            if len(data) > (MAX_HEADER if header_only else MAX_BYTES):
                raise InputError("INPUT_TOO_LARGE")
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        raise InputError("INVALID_ENCODING") from None
    except (OSError, RuntimeError, ValueError):
        raise InputError("FILE_UNAVAILABLE") from None


def safe_read(path):
    """Read a UTF-8 JSON manifest. CSV paths use the typed readers below."""
    return _read(path, ".json")


def _cells(line, number):
    try:
        return [v.strip() for v in next(csv.reader([line], strict=True, skipinitialspace=True))]
    except (csv.Error, StopIteration):
        raise InputError("INVALID_CSV", number) from None


def inspect_headers(path):
    """Inspect one line, reporting unmapped columns by index only."""
    return _headers(_read(path, ".csv", header_only=True))


def _headers(line):
    if not line.strip():
        raise InputError("EMPTY_FILE")
    if len(line.encode("utf-8")) > MAX_HEADER:
        raise InputError("INPUT_TOO_LARGE", 1)
    columns, unknown = [], []
    labels = [v.lower().replace(" ", "_") for v in _cells(line, 1)]
    is_flow = any(HEADERS.get(name) == "flow_id" for name in labels)
    for i, label in enumerate(labels, 1):
        field = "at" if label == "วันเวลา" and is_flow else HEADERS.get(label)
        if field is None:
            unknown.append(i)
        elif field in columns:
            raise InputError("DUPLICATE_COLUMN", 1, field)
        else:
            columns.append(field)
    return {"columns": columns, "unknown": unknown}


def _records(path, schema):
    stream = io.StringIO(_read(path, ".csv"), newline="")
    header = _headers(stream.readline())
    fields = header["columns"]
    if header["unknown"] or set(fields) - set(schema):
        raise InputError("UNEXPECTED_COLUMN", 1)
    for field in schema:
        if field != "fx_to_thb" and field not in fields:
            raise InputError("MISSING_COLUMN", 1, field)
    count = 0
    for line_no, line in enumerate(stream, 2):
        if not line.strip():
            continue
        count += 1
        if count > MAX_ROWS:
            raise InputError("INPUT_TOO_LARGE", line_no)
        values = _cells(line, line_no)
        if len(values) != len(fields):
            raise InputError("INVALID_CSV", line_no)
        yield {"row": line_no, **dict(zip(fields, values))}


def _common(row, time_field):
    line = row["row"]
    source = row[time_field]
    if not TIMESTAMP.fullmatch(source):
        raise InputError("INVALID_TIME", line, time_field)
    try:
        dt = datetime.fromisoformat(source)
        if not 1900 <= dt.year <= 2199:
            raise ValueError
        row[time_field] = dt.astimezone(BANGKOK)
    except ValueError:
        raise InputError("INVALID_TIME", line, time_field) from None
    row["source_time"] = source
    row["currency"] = row["currency"].upper()
    if row["currency"] not in {"THB", "USD"}:
        raise InputError("UNSUPPORTED_CURRENCY", line, "currency")
    for key in ("account_alias", "asset_id", "flow_id"):
        if key not in row:
            continue
        value = row[key]
        if not IDENTIFIER.fullmatch(value) or ".." in value or SECRET_PREFIX.match(value):
            raise InputError("INVALID_IDENTIFIER", line, key)
        if key == "account_alias" and len(re.sub(r"\D", "", value)) >= 7:
            raise InputError("INVALID_IDENTIFIER", line, key)


def _number(row, field, *, positive=False):
    raw = row[field]
    if not NUMBER.fullmatch(raw):
        raise InputError("INVALID_NUMBER", row["row"], field)
    value = Decimal(raw.replace(",", ""))
    if positive and value == 0:
        raise InputError("INVALID_NUMBER", row["row"], field)
    return value


def read_positions(path):
    result = []
    for row in _records(path, POSITIONS):
        _common(row, "as_of")
        line = row["row"]
        row["market"] = row["market"].upper()
        if row["market"] not in MARKETS:
            raise InputError("UNSUPPORTED_MARKET", line, "market")
        row["quantity"] = _number(row, "quantity")
        row["price"] = _number(row, "price", positive=True)
        fx = _number(row, "fx_to_thb", positive=True) if row.get("fx_to_thb") else None
        if row["currency"] == "THB":
            if fx is not None and fx != 1:
                raise InputError("INVALID_THB_FX", line, "fx_to_thb")
            fx = Decimal(1)
        row["fx_to_thb"] = fx
        if row["market"] == "CASH":
            row["asset_id"] = row["asset_id"].upper()
            if row["asset_id"] != row["currency"] or row["price"] != 1:
                raise InputError("INVALID_CASH", line)
        result.append(row)
    if not result:
        raise InputError("EMPTY_FILE")
    return result


def read_flows(path):
    result = []
    for row in _records(path, FLOWS):
        _common(row, "at")
        if row["currency"] != "THB":
            raise InputError("UNSUPPORTED_CURRENCY", row["row"], "currency")
        row["kind"] = row["kind"].lower()
        if row["kind"] not in {"deposit", "withdrawal"}:
            raise InputError("UNSUPPORTED_FLOW", row["row"], "kind")
        row["amount"] = _number(row, "amount", positive=True)
        result.append(row)
    return result
