"""Exercise the Webull subprocess boundary without reading local credentials."""

import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

from review_core.csv_input import InputError


class GatewayTests(unittest.TestCase):
    def setUp(self):
        from review_core import webull_bridge

        self.b = webull_bridge
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.home = Path(self.tmp.name).resolve()
        self.config = self.home / ".config/webull/profiles.json"
        self.config.parent.mkdir(parents=True)
        self.profile = {
            "version": "2.0",
            "profile": {"auth_method": "ak_sk", "region": "th", "env": "prod", "ak_sk": {}},
        }
        self.write_config()
        self.listing = [
            {"account_id": "abc-123", "account_number": "must-not-leak", "account_type": "CASH"}
        ]
        self.calls = []

        def fake_run(cmd, **kw):
            self.calls.append(cmd[1:])
            self.assertNotIn("WEBULL_APP_SECRET", kw["env"])
            self.assertNotIn("OTHER_SECRET", kw["env"])
            self.assertFalse(kw.get("shell", False))
            self.assertIs(kw["stdin"], subprocess.DEVNULL)
            result = {"list": self.listing, "balance": {"cash_balance": "35"}, "positions": []}
            return subprocess.CompletedProcess(cmd, 0, json.dumps(result[cmd[2]]).encode(), b"")

        for ctx in [
            patch.object(Path, "home", return_value=self.home),
            patch.dict("os.environ", {"OTHER_SECRET": "no"}, clear=True),
            patch.object(webull_bridge, "_verified_binary", return_value=self.home / "webull"),
            patch.object(subprocess, "run", side_effect=fake_run),
        ]:
            ctx.start()
            self.addCleanup(ctx.stop)

    def write_config(self):
        self.config.write_text(json.dumps(self.profile))

    def test_account_allowlist_only(self):
        broker = self.b.Webull()
        data = broker.fetch()
        self.assertEqual(data, ({"cash_balance": "35"}, []))
        self.assertEqual(
            self.calls,
            [
                ["account", "list"],
                ["account", "balance", "--account-id", "abc-123"],
                ["account", "positions", "--account-id", "abc-123"],
            ],
        )

    def test_missing_or_wrong_profile_refuses_access(self):
        for k, v in [
            ("region", "us"),
            ("env", "uat"),
            ("auth_method", "oauth"),
            ("endpoints", {"api": "elsewhere"}),
        ]:
            with patch.dict(self.profile["profile"], {k: v}):
                self.write_config()
                with self.assertRaises(InputError):
                    self.b.Webull().fetch()
        self.config.unlink()
        with self.assertRaises(InputError):
            self.b.Webull().fetch()
        self.assertEqual(self.calls, [])

    def test_multiple_accounts_require_explicit_stable_choice(self):
        self.listing.append({"account_id": "def-456", "account_type": "CASH"})
        broker = self.b.Webull()
        choices = broker.accounts()
        self.assertNotIn("abc-123", str(choices))
        self.assertNotIn("must-not-leak", str(choices))
        with self.assertRaises(InputError):
            broker.fetch()
        self.assertTrue(all(c == ["account", "list"] for c in self.calls))
        alias = choices[0]["alias"]
        self.listing.reverse()
        broker.fetch(alias)
        self.assertEqual(self.calls[-1][-1], "abc-123")

    def test_no_writes_with_malformed_or_unsupported_account(self):
        for item in [
            {"account_type": "MARGIN"},
            {"account_id": "--debug"},
            {"account_id": "oops;bad"},
        ]:
            with patch.dict(self.listing[0], item):
                with self.assertRaises(InputError):
                    self.b.Webull().fetch()
        self.assertTrue(all(c == ["account", "list"] for c in self.calls))

    def test_broker_failure_does_not_echo_errors(self):
        for response in [
            subprocess.CompletedProcess([], 1, b"private", b"private"),
            subprocess.CompletedProcess([], 0, b"not-json-private", b""),
            subprocess.CompletedProcess([], 0, b'{"data":[],"next_cursor":"private"}', b""),
        ]:
            with patch.object(subprocess, "run", return_value=response):
                with self.assertRaises(InputError) as err:
                    self.b.Webull().fetch()
                self.assertNotIn("private", str(err.exception))

    def test_account_id_mismatch_is_blocked(self):
        def mix(cmd, **kwargs):
            return subprocess.CompletedProcess(
                cmd,
                0,
                json.dumps(
                    self.listing if cmd[2] == "list" else {"account_id": "unmatched"}
                ).encode(),
                b"",
            )

        with patch.object(subprocess, "run", side_effect=mix), self.assertRaises(InputError):
            self.b.Webull().fetch()

    def test_cli_timeout_becomes_safe_failure(self):
        with patch.object(subprocess, "run", side_effect=subprocess.TimeoutExpired("private", 1)):
            with self.assertRaises(InputError) as err:
                self.b.Webull().fetch()
        self.assertEqual(err.exception.code, "WEBULL_TIMEOUT")

    def test_changed_profile_stops_before_next_call(self):
        def changed(cmd, **kwargs):
            self.profile["profile"]["env"] = "uat"
            self.write_config()
            return subprocess.CompletedProcess(cmd, 0, json.dumps(self.listing).encode(), b"")

        with patch.object(subprocess, "run", side_effect=changed) as run:
            with self.assertRaises(InputError):
                self.b.Webull().fetch()
            self.assertEqual(run.call_count, 1)


class VerificationTests(unittest.TestCase):
    def test_untrusted_or_missing_executable(self):
        from review_core import webull_bridge

        with (
            tempfile.TemporaryDirectory() as tmp,
            patch.object(Path, "home", return_value=Path(tmp)),
        ):
            folder = Path(tmp) / ".local/bin"
            folder.mkdir(parents=True)
            with self.assertRaises(InputError):
                webull_bridge._verified_binary()
            for name in ["webull", "webull.exe"]:
                p = folder / name
                p.write_bytes(b"unknown binary")
                p.chmod(0o755)
            with self.assertRaises(InputError):
                webull_bridge._verified_binary()
