"""Build the opt-in two-skill ZIP separately from the review-only release."""

from hashlib import sha256
from pathlib import Path
from zipfile import ZipFile, ZipInfo

if __package__:
    from . import package_skill
else:
    import package_skill


VERSION = "0.1.0-beta.1"
SKILLS = {
    package_skill.NAME: package_skill.MEMBERS,
    "thai-investor": (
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
    ),
}


def _collect(root: Path) -> dict[str, str]:
    files = {}
    for slug, members in SKILLS.items():
        source = root / "skills" / slug
        if source.is_symlink() or any(path.is_symlink() for path in source.rglob("*")):
            raise ValueError(f"Symbolic links in {slug} are unsupported")
        for name in (*members, "LICENSE"):
            path = root / "LICENSE" if name == "LICENSE" else source / name
            if not path.is_file():
                raise ValueError(f"Missing release file: {slug}/{name}")
            files[f"{slug}/{name}"] = path.read_text(encoding="utf-8")
        text = files[f"{slug}/SKILL.md"]
        if not text.startswith(f"---\nname: {slug}\n"):
            raise ValueError(f"Expected skill name {slug}")
        # The review-only validator checks the same frontmatter but hardcodes its slug.
        package_skill.validate_skill(
            text.replace(f"name: {slug}\n", f"name: {package_skill.NAME}\n", 1)
        )
    return files


def build(root: Path) -> Path:
    dist = root / "dist" / "kit"
    archive = dist / f"thai-investor-kit-v{VERSION}.zip"
    sums = dist / "SHA256SUMS"
    paths = (root / "skills", root / "LICENSE", dist.parent, dist, archive, sums)
    if any(path.is_symlink() for path in paths):
        raise ValueError("Package paths cannot be symbolic links")
    files = _collect(root)
    dist.mkdir(exist_ok=True, parents=True)
    with ZipFile(archive, "w") as bundle:
        for name, text in sorted(files.items()):
            entry = ZipInfo(name, (1980, 1, 1, 0, 0, 0))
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
        raise SystemExit(f"Kit build failed: {error}") from None
    print((output.parent / "SHA256SUMS").read_text(encoding="ascii"), end="")
