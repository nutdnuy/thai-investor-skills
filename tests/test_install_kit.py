import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from tests import INVEST


class InstallKitTests(unittest.TestCase):
    def test_clean_project_both_layouts_and_no_overwrite(self):
        installer = INVEST.parents[1] / "tools/install_kit.py"
        for client, folder in (("claude", ".claude"), ("codex", ".agents")):
            with self.subTest(client=client), tempfile.TemporaryDirectory() as temp:
                root = Path(temp).resolve()
                project = root / "ทดสอบ ติดตั้ง"
                env = {"HOME": str(root), "USERPROFILE": str(root)}
                command = [
                    sys.executable,
                    "-B",
                    str(installer),
                    "--client",
                    client,
                    "--project",
                    str(project),
                    "--broker",
                    "none",
                ]
                subprocess.run(
                    command, env=env, capture_output=True, check=True, cwd=root, timeout=15
                )
                installed = project / folder / "skills"
                self.assertTrue((installed / "thai-portfolio-review/SKILL.md").is_file())
                entry = installed / "thai-investor/scripts/invest.py"

                def run(*args):
                    return json.loads(
                        subprocess.check_output(
                            [sys.executable, "-B", str(entry), *args], env=env, cwd=root, timeout=15
                        )
                    )

                self.assertEqual(run("start")["broker"], "none")
                self.assertEqual(run("demo")["status"], "simulated")
                order = run(
                    "preview",
                    "--broker",
                    "webull",
                    "--side",
                    "BUY",
                    "--symbol",
                    "XYZ",
                    "--limit",
                    "5",
                    "--quantity",
                    "2",
                )
                self.assertEqual(run("submit", order["order"]["id"])["status"], "simulated")
                entry.write_text("preserve")
                r = subprocess.run(command, env=env, capture_output=True, cwd=root, timeout=15)
                self.assertNotEqual(r.returncode, 0)
                self.assertEqual(entry.read_text(), "preserve")
