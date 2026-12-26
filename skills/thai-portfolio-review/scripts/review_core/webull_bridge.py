"""Pinned Webull CLI adapter. No login, credential lookup or general CLI dispatcher."""

import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import sys
from decimal import Decimal

from .csv_input import InputError

# SHA-256 of the extracted executables, not the archives. Verified against the
# checksummed official v1.1.0 archives (webull-inc/webull-openapi-cli, b2d48cf).
BINARIES = frozenset(
    {
        "a45661e901cbb044019b2c2545c626fb4b7593d4922ad546f33c64f743696947",
        "ab3bbba7b0022656a145ec15adf06cccda014c02ceeaeb7b97e5a78a96a309a2",
        "7ea1c26addc5e43e573ffae20ac04cef446658ccaef5c4eedc62333d29f9f7b9",
        "4bf4442bcf0da4a51b5d036a249d756de585bbc504377a29d970c96dd53c2891",
        "3376bf4a4e0e2b597bc76414069c44f57f5215bd35295e6ed033abadae40d69c",
        "8d46add895ccecbbb6ab4f76a44c5ad13ca5c595200ac6305c1fcaad06a89571",
    }
)
IDENTIFIER = re.compile(r"[A-Za-z0-9][A-Za-z0-9_-]{0,127}")


def _verified_binary():
    path = Path.home() / ".local/bin" / ("webull.exe" if sys.platform == "win32" else "webull")
    try:
        if not path.is_file():
            raise InputError("WEBULL_CLI_MISSING")
        if path.resolve() != path or not os.access(path, os.X_OK):
            raise InputError("WEBULL_CLI_UNVERIFIED")
        with path.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        if digest not in BINARIES:
            raise InputError("WEBULL_CLI_UNVERIFIED")
    except (OSError, RuntimeError):
        raise InputError("WEBULL_CLI_UNVERIFIED") from None
    return path


def _fields(pairs):
    obj = {}
    for k, v in pairs:
        if k in obj:
            raise ValueError("duplicate JSON field")
        obj[k] = v
    return obj


def _preflight():
    if any(k.upper().startswith("WEBULL_") for k in os.environ):
        raise InputError("WEBULL_ENV_OVERRIDE")
    exe = _verified_binary()
    # profiles.json is the CLI's non-secret profile. Do not call 'auth status'
    # or 'doctor', which can return fragments of a key or token.
    file = Path.home() / ".config/webull/profiles.json"
    try:
        if not file.is_file():
            raise InputError("WEBULL_LOGIN_REQUIRED")
        if file.resolve() != file or file.stat().st_size > 65536:
            raise InputError("WEBULL_PROFILE_INVALID")
        config = json.loads(file.read_bytes(), object_pairs_hook=_fields)
        p = config.get("profile")
        if not p:
            raise InputError("WEBULL_LOGIN_REQUIRED")
        if config.get("version") != "2.0" or p.get("auth_method") != "ak_sk":
            raise InputError("WEBULL_PROFILE_INVALID")
        if p.get("region") != "th" or p.get("env") != "prod" or p.get("endpoints"):
            raise InputError("WEBULL_WRONG_REGION_OR_ENV")
        if not isinstance(p.get("ak_sk"), dict):
            raise InputError("WEBULL_PROFILE_INVALID")
    except (OSError, ValueError, AttributeError, RecursionError, RuntimeError):
        raise InputError("WEBULL_PROFILE_INVALID") from None
    return exe


def status():
    _preflight()
    return {
        "mode": "webull_status",
        "status": "configured",
        "region": "th",
        "environment": "prod",
        "cli_version": "1.1.0",
        "account_access_tested": False,
    }


def _environment():
    # No API-key, proxy, shell startup, library injection, or arbitrary environment overrides.
    keep = {
        "HOME",
        "USER",
        "LOGNAME",
        "LANG",
        "TMPDIR",
        "XDG_RUNTIME_DIR",
        "DBUS_SESSION_BUS_ADDRESS",
        "USERPROFILE",
        "SYSTEMROOT",
        "LOCALAPPDATA",
        "APPDATA",
        "TEMP",
        "TMP",
    }
    child = {k: v for k, v in os.environ.items() if k.upper() in keep}
    child["HOME"] = str(Path.home())
    if os.name == "nt":
        child["USERPROFILE"] = str(Path.home())
    child["PATH"] = os.defpath
    return child


def _read(action, account=None):
    if action == "list" and account is None:
        words = ["account", "list"]
    elif (
        action in ("balance", "positions")
        and isinstance(account, str)
        and IDENTIFIER.fullmatch(account)
    ):
        words = ["account", action, "--account-id", account]
    else:
        raise InputError("WEBULL_DENIED")
    exe = _preflight()
    try:
        res = subprocess.run(
            [str(exe), *words],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            cwd=exe.parent,
            env=_environment(),
            shell=False,
            timeout=40,
            check=False,
        )
    except subprocess.TimeoutExpired:
        raise InputError("WEBULL_TIMEOUT") from None
    except OSError:
        raise InputError("WEBULL_CLI_FAILED") from None
    if res.returncode:
        raise InputError("WEBULL_READ_FAILED")
    if len(res.stdout) > 8 * 1024 * 1024:
        raise InputError("WEBULL_INCOMPLETE")
    try:
        response = json.loads(res.stdout, object_pairs_hook=_fields, parse_float=Decimal)
    except (ValueError, RecursionError):
        raise InputError("WEBULL_INVALID_RESPONSE") from None
    if isinstance(response, dict) and ("error_code" in response or "error" in response):
        raise InputError("WEBULL_READ_FAILED")
    return response


class Webull:
    """Retrieve one cash account. Public aliases never include broker identifiers."""

    def _index(self):
        records = _read("list")
        if not isinstance(records, list) or not records or len(records) > 100:
            raise InputError("WEBULL_ACCOUNTS_UNAVAILABLE")
        index = {}
        for row in records:
            if not isinstance(row, dict):
                raise InputError("WEBULL_INVALID_RESPONSE")
            ident = row.get("account_id")
            if not isinstance(ident, str) or not IDENTIFIER.fullmatch(ident):
                raise InputError("WEBULL_INVALID_RESPONSE")
            alias = "C-" + hashlib.sha256(("webull-th:" + ident).encode()).hexdigest()[:10]
            if alias in index:
                raise InputError("WEBULL_INVALID_RESPONSE")
            index[alias] = (ident, row.get("account_type") == "CASH")
        return index

    def accounts(self):
        return [{"alias": a, "supported": eligible} for a, (_, eligible) in self._index().items()]

    def fetch(self, alias=None):
        index = self._index()
        if alias is None:
            if len(index) != 1:
                raise InputError("WEBULL_SELECT_ACCOUNT")
            alias = next(iter(index))
        if alias not in index:
            raise InputError("WEBULL_UNKNOWN_ACCOUNT")
        ident, eligible = index[alias]
        if not eligible:
            raise InputError("WEBULL_CASH_ONLY")
        balance = _read("balance", ident)
        if not isinstance(balance, dict) or balance.get("account_id", ident) != ident:
            raise InputError("WEBULL_ACCOUNT_MISMATCH")
        positions = _read("positions", ident)
        if isinstance(positions, list) and any(
            isinstance(r, dict) and r.get("account_id", ident) != ident for r in positions
        ):
            raise InputError("WEBULL_ACCOUNT_MISMATCH")
        return balance, positions
