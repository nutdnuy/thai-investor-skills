"""Use the same scripts that ship in the distribution."""

from pathlib import Path
import sys

SKILL = Path(__file__).resolve().parents[1] / "skills" / "thai-portfolio-review"
sys.path.insert(0, str(SKILL / "scripts"))

INVEST = SKILL.parent / "thai-investor"
sys.path.insert(0, str(INVEST / "scripts"))
