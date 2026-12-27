"""Install the allowlisted kit into a project, then run offline first-time setup."""

import argparse
import json
from pathlib import Path
import subprocess
import sys
import tempfile

from package_kit import SKILLS, _collect

CLIENTS = {"codex": ".agents", "claude": ".claude"}
PROVIDERS = ("none", "webull", "settrade", "bitkub", "innovestx", "mt5")


def install(project, client):
    parent = project.resolve() / CLIENTS[client]
    target = parent / "skills"
    if parent.is_symlink() or target.is_symlink():
        raise ValueError("Choose a project without linked skill paths.")
    target.mkdir(exist_ok=True, parents=True)
    files = _collect(Path(__file__).resolve().parents[1])
    with tempfile.TemporaryDirectory(dir=target) as folder:
        for name, text in files.items():
            path = Path(folder) / name
            path.parent.mkdir(exist_ok=True, parents=True)
            path.write_bytes(text.encode("utf-8"))
        for name in SKILLS:
            if (target / name).exists() or (target / name).is_symlink():
                raise ValueError(
                    "Skills already installed. Choose a clean project to avoid overwriting files."
                )
        for name in SKILLS:
            (Path(folder) / name).rename(target / name)
    return target / "thai-investor/scripts/invest.py"


def setup(cli, broker):
    def run(*args):
        output = subprocess.check_output([sys.executable, "-B", str(cli), *args], timeout=15)
        return json.loads(output)

    first = run("start")
    if not broker and first["status"] == "onboarding" and sys.stdin.isatty():
        print("เริ่มด้วยโหมดจำลอง เลือกโบรกเกอร์หลักหรือกด Enter เพื่อไปเลือกในแชต")
        print("none สำหรับวางแผนอย่างเดียว · webull · settrade · bitkub · innovestx · mt5")
        print("ถ้าเลือก ระบบจะจำชื่อผู้ให้บริการใน ~/.thai-investor/ โดยไม่ขอคีย์")
        broker = input("> ").strip().lower()
        if broker and broker not in PROVIDERS:
            print("ยังไม่ได้บันทึกตัวเลือก เลือกอีกครั้งในแชตได้")
            return
    if broker:
        run("onboard", "--broker", broker)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--client", choices=CLIENTS, required=True)
    parser.add_argument("--project", type=Path, required=True)
    parser.add_argument("--broker", choices=PROVIDERS, help="Remember the choice for this OS user")
    args = parser.parse_args()
    if sys.version_info < (3, 11):
        sys.exit("Python 3.11+ required.")
    try:
        cli = install(args.project, args.client)
    except ValueError as error:
        sys.exit(str(error))
    except OSError:
        sys.exit("Cannot install into this project. Check the destination and permissions.")
    try:
        setup(cli, args.broker)
    except (subprocess.SubprocessError, EOFError, KeyboardInterrupt, OSError):
        print("ติดตั้งแล้ว แต่ยังตั้งค่าไม่เสร็จ ตรวจสิทธิ์โฟลเดอร์และเริ่มอีกครั้งในแชต")
    prefix = "$" if args.client == "codex" else "/"
    print(f"เปิดโปรเจกต์ เริ่มแชตใหม่ แล้วพิมพ์ {prefix}thai-investor เริ่มต้น")


if __name__ == "__main__":
    main()
