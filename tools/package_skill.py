"""Build a reproducible, single-folder skill ZIP and SHA256SUMS with Python 3.11+."""

from hashlib import sha256
from pathlib import Path
import re
from zipfile import ZipFile, ZipInfo

NAME = "thai-portfolio-review"
VERSION = "0.2.1-rc.1"

# Named files only. Extra portfolios, local notes and Python caches stay private.
MEMBERS = (
    "SKILL.md",
    "assets/demo/positions.csv",
    "assets/demo/flows.csv",
    "assets/demo/manifest.json",
    "assets/demo/one-day-th.csv",
    "references/input.md",
    "references/privacy.md",
    "references/recovery.md",
    "references/report.md",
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


def validate_skill(text: str) -> None:
    """Check this project's two-line frontmatter convention, without a YAML parser."""
    match = re.match(rf"---\nname: {NAME}\ndescription: ([^\n]+)\n---\n", text)
    if not match or not text[match.end() :].strip():
        raise ValueError("Expected name, description and a non-empty SKILL.md body")
    description = match[1].strip()
    if (
        not 1 <= len(description) <= 1024
        or not description[0].isalnum()
        or ": " in description
        or " #" in description
        or description.endswith(":")
    ):
        raise ValueError("Expected a plain single-line description of 1–1024 characters")


def build(root: Path) -> Path:
    source = root / "skills" / NAME
    dist = root / "dist"
    archive = dist / f"{NAME}-v{VERSION}.zip"
    sums = dist / "SHA256SUMS"
    if any(p.is_symlink() for p in (source.parent, source, root / "LICENSE", dist, archive, sums)):
        raise ValueError("Package paths cannot be symbolic links")
    if any(p.is_symlink() for p in source.rglob("*")):
        raise ValueError("Symbolic links in the skill directory are unsupported")

    paths = {member: source / member for member in MEMBERS}
    paths["LICENSE"] = root / "LICENSE"
    validator = "scripts/review_core/validate.py"
    if (source / validator).exists():
        paths[validator] = source / validator
    for name, path in paths.items():
        if not path.is_file():
            raise ValueError(f"Missing release file: {name}")
    # Read as UTF-8 with universal newlines for consistent Windows and Unix builds.
    files = {name: path.read_text(encoding="utf-8") for name, path in paths.items()}
    validate_skill(files["SKILL.md"])

    dist.mkdir(exist_ok=True)
    with ZipFile(archive, "w") as bundle:
        for name, text in sorted(files.items()):
            entry = ZipInfo(f"{NAME}/{name}", (1980, 1, 1, 0, 0, 0))
            entry.create_system = 3
            entry.external_attr = 0o100644 << 16
            bundle.writestr(entry, text.encode("utf-8"))
    digest = sha256(archive.read_bytes()).hexdigest()
    sums.write_bytes(f"{digest}  {archive.name}\n".encode("ascii"))
    return archive


if __name__ == "__main__":
    try:
        output = build(Path(__file__).resolve().parents[1])
    except (OSError, ValueError) as error:
        raise SystemExit(f"Package build failed: {error}") from None
    print(output.name)
    print((output.parent / "SHA256SUMS").read_text(encoding="ascii"), end="")
