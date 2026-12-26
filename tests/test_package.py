"""Verify the actual install tree, without packaging local portfolio files."""

import hashlib
from pathlib import Path
import tempfile
import unittest
import zipfile

from tools.package_skill import build


SLUG = "thai-portfolio-review"
META = "---\nname: thai-portfolio-review\ndescription: Use when reviewing a portfolio.\n---\n# Review\n"
FILES = (
    "assets/demo/positions.csv",
    "assets/demo/flows.csv",
    "assets/demo/one-day-th.csv",
    "assets/demo/manifest.json",
    "references/input.md",
    "references/report.md",
    "references/privacy.md",
    "references/recovery.md",
    "references/webull.md",
    "scripts/review.py",
    "scripts/review_core/__init__.py",
    "scripts/review_core/csv_input.py",
    "scripts/review_core/valuation.py",
    "scripts/review_core/reconcile.py",
    "scripts/review_core/render.py",
    "scripts/review_core/webull_bridge.py",
    "scripts/review_core/webull_cloud.py",
    "scripts/review_core/webull_th.py",
)


class PackageTests(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.source = self.root / "skills" / SLUG
        (self.root / "LICENSE").write_text("Example license\n", encoding="utf-8")
        for item in FILES:
            path = self.source / item
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("Example\n", encoding="utf-8")
        self.skill = self.source / "SKILL.md"
        self.skill.write_text(META, encoding="utf-8")

    def test_archive_has_one_install_root_and_only_release_files(self):
        for private in (
            ".env",
            "assets/demo/personal.csv",
            "references/local.md",
            "scripts/__pycache__/local.pyc",
            "scripts/review_core/personal.py",
        ):
            path = self.source / private
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(b"private")
        archive = build(self.root)
        self.assertTrue(archive.is_file(), "Missing release ZIP")
        self.assertEqual(archive.name, f"{SLUG}-v0.2.1-rc.1.zip")
        with zipfile.ZipFile(archive) as packed:
            self.assertEqual(
                sorted(packed.namelist()),
                sorted(f"{SLUG}/{f}" for f in (*FILES, "SKILL.md", "LICENSE")),
            )
            self.assertEqual(packed.read(f"{SLUG}/LICENSE"), b"Example license\n")
            self.assertEqual(packed.read(f"{SLUG}/SKILL.md").decode(), META)
            installed = self.root / "พอร์ต ทดลอง" / ".agents" / "skills"
            packed.extractall(installed)
            self.assertTrue((installed / SLUG / "scripts" / "review.py").is_file())

    def test_archive_bytes_and_checksum_do_not_depend_on_checkout_metadata(self):
        archive = build(self.root)
        self.assertTrue(archive.is_file(), "Missing release ZIP")
        original = archive.read_bytes()
        self.skill.chmod(0o755)
        self.skill.write_bytes(META.replace("\n", "\r\n").encode())
        self.assertEqual(build(self.root).read_bytes(), original)
        digest = hashlib.sha256(original).hexdigest()
        self.assertEqual((archive.parent / "SHA256SUMS").read_text(), f"{digest}  {archive.name}\n")

    def test_missing_fixture_fails_instead_of_shipping_a_broken_demo(self):
        (self.source / "assets/demo/flows.csv").unlink()
        with self.assertRaises(ValueError):
            build(self.root)

    def test_missing_webull_module_or_guide_blocks_packaging(self):
        for item in FILES:
            if "webull" not in item:
                continue
            path = self.source / item
            path.unlink()
            with self.subTest(item=item), self.assertRaisesRegex(ValueError, item):
                build(self.root)
            path.write_text("Example\n", encoding="utf-8")

    def test_directory_symlink_cannot_pull_in_another_tree(self):
        actual = self.source / "assets"
        external = self.root / "external"
        actual.rename(external)
        try:
            actual.symlink_to(external, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"Symlinks unavailable on this host: {exc}")
        with self.assertRaises(ValueError):
            build(self.root)

    def test_invalid_metadata_is_rejected(self):
        for invalid in (
            "",
            META.replace(SLUG, "wrong-name"),
            META.replace("Use when reviewing a portfolio.", ""),
            META.replace("Use when", "x" * 1025),
            META.replace("Use when", ">\n  Use when"),
            META.replace("description:", "name: x\ndescription:"),
        ):
            with self.subTest(frontmatter=invalid[:32]), self.assertRaises(ValueError):
                self.skill.write_text(invalid, encoding="utf-8")
                build(self.root)
