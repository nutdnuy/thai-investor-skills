"""Check the two-skill archive without reading or writing any user configuration."""

from hashlib import sha256
from pathlib import Path
import tempfile
import unittest
from zipfile import ZipFile

from tools import package_kit, package_skill


INVEST = (
    "SKILL.md",
    "references/brokers.md",
    "scripts/invest.py",
    "scripts/invest_core/__init__.py",
    "scripts/invest_core/approval.py",
    "scripts/invest_core/broker_common.py",
    "scripts/invest_core/brokers.py",
    "scripts/invest_core/confirm.html",
    "scripts/invest_core/digital.py",
    "scripts/invest_core/journey.py",
    "scripts/invest_core/mt5.py",
    "scripts/invest_core/orders.py",
    "scripts/invest_core/settrade.py",
    "scripts/invest_core/webull.py",
)


class KitTests(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(tempfile.TemporaryDirectory()))
        (self.root / "LICENSE").write_bytes(b"Example license\n")
        self.invest = self.root / "skills" / "thai-investor"
        self.expected = []
        for slug, members in (
            ("thai-investor", INVEST),
            ("thai-portfolio-review", package_skill.MEMBERS),
        ):
            skill = self.root / "skills" / slug
            self.expected.append(f"{slug}/LICENSE")
            for name in members:
                self.expected.append(f"{slug}/{name}")
                path = skill / name
                path.parent.mkdir(exist_ok=True, parents=True)
                path.write_bytes(b"Demo\n")
            (skill / "SKILL.md").write_bytes(
                f"---\nname: {slug}\ndescription: Example\n---\n# Demo\n".encode()
            )

    def test_exact_contents_repeatable_and_separate_from_read_only_release(self):
        old = package_skill.build(self.root)
        original = old.read_bytes()
        old_sums = (old.parent / "SHA256SUMS").read_bytes()
        for name in (".env", "profile.json", "scripts/invest_core/private.py", "orders.log"):
            (self.invest / name).write_bytes(b"private")
        path = package_kit.build(self.root)
        self.assertEqual(path, self.root / "dist/kit/thai-investor-kit-v0.1.0-beta.1.zip")
        data = path.read_bytes()
        with ZipFile(path) as archive:
            self.assertEqual(sorted(archive.namelist()), sorted(self.expected))
            for slug in ("thai-investor", "thai-portfolio-review"):
                self.assertEqual(archive.read(f"{slug}/LICENSE"), b"Example license\n")
                self.assertIn(f"name: {slug}\n".encode(), archive.read(f"{slug}/SKILL.md"))
        (self.invest / "scripts/invest.py").write_bytes(b"Demo\r\n")
        self.assertEqual(package_kit.build(self.root).read_bytes(), data)
        checksum = (path.parent / "SHA256SUMS").read_text(encoding="ascii")
        self.assertEqual(checksum, f"{sha256(data).hexdigest()}  {path.name}\n")
        self.assertEqual(old.read_bytes(), original)
        self.assertEqual((old.parent / "SHA256SUMS").read_bytes(), old_sums)

    def test_missing_kit_component_blocks_build(self):
        for name in INVEST:
            path = self.invest / name
            content = path.read_bytes()
            path.unlink()
            with self.subTest(file=name), self.assertRaisesRegex(ValueError, name):
                package_kit.build(self.root)
            path.write_bytes(content)
        self.assertFalse((self.root / "dist/kit/SHA256SUMS").exists())

    def test_wrong_skill_name_rejected(self):
        other = self.root / "skills/thai-portfolio-review/SKILL.md"
        (self.invest / "SKILL.md").write_bytes(other.read_bytes())
        with self.assertRaises(ValueError):
            package_kit.build(self.root)

    def test_reject_linked_sources_and_outputs(self):
        directory = self.invest / "scripts"
        external = self.root / "elsewhere"
        directory.rename(external)
        try:
            directory.symlink_to(external, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable on this host: {exc}")
        with self.assertRaises(ValueError):
            package_kit.build(self.root)
        directory.unlink()
        external.rename(directory)
        (self.root / "dist").mkdir(exist_ok=True)
        (self.root / "dist/kit").symlink_to(self.invest, target_is_directory=True)
        with self.assertRaises(ValueError):
            package_kit.build(self.root)
