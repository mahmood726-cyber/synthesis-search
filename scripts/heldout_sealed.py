"""The one-time score on the sealed DTA topics. See docs/dta-sealed-protocol.md.

Runs scripts/heldout_dta.py unchanged on the other half of its split.
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

import heldout_dta as base  # noqa: E402

base.PROTOCOL = ROOT / "docs" / "dta-sealed-protocol.md"
base.FROZEN = ROOT / "data" / "benchmark" / "clef2019-dta-sealed.json"
base.OUT = ROOT / "reports" / "fidelity-dta-sealed.json"
_halves = base.halves
base.halves = lambda ids: tuple(reversed(_halves(ids)))  # score the sealed half

if __name__ == "__main__":
    sys.exit(base.main())
