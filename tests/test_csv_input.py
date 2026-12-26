"""Contract tests for untrusted local investor files. Only synthetic data."""

import os
import sys
import tempfile
import unittest
from decimal import Decimal
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1] / "skills/thai-portfolio-review"
sys.path.insert(0, str(SKILL / "scripts"))

from review_core.csv_input import (
    InputError,
    inspect_headers,
    read_flows,
    read_positions,
    safe_read,
)


DEMO = SKILL / "assets/demo"
HEADER = "as_of,account_alias,market,asset_id,quantity,price,currency,fx_to_thb\n"
ROW = "2026-12-14T20:00:00Z,ก,US,BRK.B,0.123456789,150.25,USD,33.125"


class CsvTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.path = self.root / "ยอด พอร์ต.csv"

    def write(self, data):
        self.path.write_text(data, encoding="utf-8", newline="")
        return self.path

    def test_thai_template_has_the_same_positions_as_english(self):
        english = read_positions(DEMO / "positions.csv")
        thai = read_positions(DEMO / "one-day-th.csv")
        self.assertEqual([r["row"] for r in english], [2, 3, 4, 5, 6, 7])
        self.assertEqual([dict(r, row=0) for r in english[3:]], [dict(r, row=0) for r in thai])

    def test_fractional_shares_and_utc_rollover(self):
        (result,) = read_positions(self.write(HEADER + ROW))
        self.assertEqual(result["as_of"].isoformat(), "2026-12-15T03:00:00+07:00")
        self.assertEqual(result["source_time"], "2026-12-14T20:00:00Z")
        self.assertEqual(result["account_alias"], "ก")
        self.assertEqual(result["quantity"], Decimal("0.123456789"))
        self.assertEqual(result["price"], Decimal("150.25"))
        self.assertEqual(result["fx_to_thb"], Decimal("33.125"))

    def test_missing_usd_fx_is_unknown_even_if_column_absent(self):
        for header, data in [
            (HEADER, ROW.removesuffix("33.125")),
            (HEADER.replace(",fx_to_thb", ""), ROW.rsplit(",", 1)[0]),
        ]:
            with self.subTest(header=header):
                self.assertIsNone(read_positions(self.write(header + data))[0]["fx_to_thb"])

    def test_reordered_spaced_headers_and_bom(self):
        rows = read_positions(
            self.write(
                "\ufeffAsset ID,Quantity,market,ราคาต่อหน่วย,Account Alias, currency ,As Of\r\n"
                'THB,"10,000.50",cash,1,A,thb,2026-12-15T14:00+07:00\r\n'
            )
        )
        self.assertEqual(rows[0]["market"], "CASH")
        self.assertEqual(rows[0]["quantity"], Decimal("10000.50"))
        self.assertEqual(rows[0]["fx_to_thb"], Decimal(1))

    def test_inspect_does_not_decode_or_echo_body_or_unknown_headers(self):
        self.path.write_bytes(b"price,Jane private name,amount,1234567890\n\xff\x00")
        info = inspect_headers(self.path)
        self.assertEqual(info["columns"], ["price", "amount"])
        self.assertEqual(info["unknown"], [2, 4])
        self.assertNotIn("Jane", str(info))
        self.assertNotIn("1234567890", str(info))

    def test_bad_inputs_fail_at_source_without_echo(self):
        cases = [
            ("as_of", "03/04/69"),
            ("as_of", "2026-12-14T20:00:00"),
            ("as_of", "2026-02-29T10:00:00+07:00"),
            ("as_of", "2026-02-01T10:00:00+07:60"),
            ("as_of", "2569-02-01T10:00:00+07:00"),
            ("quantity", "NaN"),
            ("quantity", "-3"),
            ("quantity", "1e300"),
            ("quantity", "1.0000000000001"),
            ("quantity", ""),
            ("price", "Infinity"),
            ("price", "-1"),
            ("price", "=A1"),
            ("fx_to_thb", "0"),
            ("currency", "GBP"),
            ("market", "TFEX"),
            ("asset_id", "https://invalid.example"),
            ("asset_id", "@formula"),
            ("asset_id", "=1+1"),
            ("asset_id", "../statement"),
            ("account_alias", "1234567890123"),
            ("account_alias", "A\x00B"),
            ("account_alias", "foo@example.com"),
            ("account_alias", "ชื่อ นามสกุล"),
        ]
        for name, value in cases:
            with self.subTest(name=name, value=value):
                values = ROW.split(",")
                values[HEADER.strip().split(",").index(name)] = value
                with self.assertRaises(InputError) as failure:
                    read_positions(self.write(HEADER + "\n" + ",".join(values)))
                err = failure.exception
                self.assertEqual((err.row, err.field), (3, name))
                self.assertNotIn("1234567890123", str(err))

    def test_bad_headers_and_row_width_cannot_be_silently_discarded(self):
        for data in [
            "",
            HEADER,
            HEADER + ROW + ",extra",
            HEADER + ROW.rsplit(",", 1)[0],
            HEADER.rstrip() + ",จำนวน\n" + ROW + ",9",
            HEADER.replace("market", "account_number") + ROW,
            HEADER.rstrip() + ",note\n" + ROW + ",=malformed",
            HEADER.replace(",market", "") + ROW.replace(",US,", ","),
            HEADER + '"unterminated',
        ]:
            with self.subTest(data=data), self.assertRaises(InputError):
                read_positions(self.write(data))

    def test_cash_must_match_unit_price_and_currency(self):
        for row in [
            "CASH,THB,2000,2,THB,1",
            "CASH,USD,2000,1,THB,1",
            "TH,ABC,2000,1,THB,33",
            "CASH,THB,-2,1,THB,1",
        ]:
            with self.subTest(row=row), self.assertRaises(InputError):
                read_positions(self.write(HEADER + "2026-11-30T23:00:00+07:00,A," + row))

    def test_flows_are_thb_external_amounts_with_direction_separate(self):
        header = "at,account_alias,flow_id,kind,amount,currency\n"
        begin = "2026-12-14T20:00Z,A,ID-1,"
        (row,) = read_flows(self.write(header + begin + "withdrawal,500.75,THB"))
        self.assertEqual(row["at"].isoformat(), "2026-12-15T03:00:00+07:00")
        self.assertEqual((row["kind"], row["amount"]), ("withdrawal", Decimal("500.75")))
        self.assertEqual(read_flows(self.write(header)), [])
        for invalid in [
            "withdrawal,-1,THB",
            "deposit,0,THB",
            "deposit,1,USD",
            "transfer,20,THB",
            "deposit,1e9,THB",
        ]:
            with self.subTest(invalid=invalid), self.assertRaises(InputError):
                read_flows(self.write(header + begin + invalid))

    def test_rejects_likely_secrets_in_identifiers(self):
        for value in ["sk-" + "a" * 24, "api_key_ABCDE", "secret-token", "ghp_" + "z" * 34]:
            with self.subTest(value=value):
                with self.assertRaises(InputError) as err:
                    read_positions(self.write(HEADER + ROW.replace("BRK.B", value)))
                self.assertNotIn(value, str(err.exception))

    def test_thai_stock_ampersand(self):
        (row,) = read_positions(
            self.write(HEADER + "2026-12-15T14:00+07:00,local,SET,S&J,100,40,THB,1")
        )
        self.assertEqual(row["asset_id"], "S&J")

    def test_thai_cashflows(self):
        self.write(
            "วันเวลา,ชื่อแทนบัญชี,รหัสรายการ,ประเภทรายการ,จำนวนเงิน,สกุลเงิน\n"
            "2026-12-14T20:00:00Z,ก,F001,deposit,2500.75,THB"
        )
        self.assertIn("at", inspect_headers(self.path)["columns"])
        self.assertEqual(read_flows(self.path)[0]["amount"], Decimal("2500.75"))

    def test_only_expected_local_file_types_and_paths(self):
        for name, fn in [
            (".env", safe_read),
            (".env.csv", read_positions),
            ("token.json", safe_read),
            ("unrelated.txt", read_positions),
        ]:
            path = self.root / name
            path.write_text(HEADER + ROW, encoding="utf-8")
            with self.subTest(name=name), self.assertRaises(InputError):
                fn(path)
        for path in [self.root / "absent.csv", self.root, "https://invalid.example/data.csv"]:
            with self.subTest(path=path), self.assertRaises(InputError):
                read_positions(path)

    def test_manifest_is_utf8_sig_and_size_limited(self):
        path = self.root / "portfolio.json"
        path.write_bytes(b"\xef\xbb\xbf{}")
        self.assertEqual(safe_read(path), "{}")
        path.write_bytes(b"\xff")
        with self.assertRaises(InputError):
            safe_read(path)
        with path.open("wb") as output:
            output.truncate(4 * 1024 * 1024 + 1)
        with self.assertRaises(InputError):
            safe_read(path)

    @unittest.skipIf(os.name == "nt", "Windows may require elevated symlink privileges")
    def test_symlinks_and_non_regular_files_blocked(self):
        source = self.write(HEADER + ROW)
        link = self.root / "link.csv"
        link.symlink_to(source)
        via_parent = self.root / "alias"
        via_parent.symlink_to(self.root, target_is_directory=True)
        for path in (link, via_parent / source.name):
            with self.subTest(path=path), self.assertRaises(InputError):
                read_positions(path)
        directory = self.root / "folder.csv"
        directory.mkdir()
        with self.assertRaises(InputError):
            inspect_headers(directory)
