"""Where the one set of video pack fixtures lives (contract/tests/fixtures)."""

import sys
from pathlib import Path

PACKS = Path(__file__).resolve().parents[2] / "contract" / "tests" / "fixtures" / "video_pack"

# The tests of the contract hold the builders of format 6 packs: `from pack_data import case_pack`.
CONTRACT_TESTS = str(PACKS.parent.parent)
if CONTRACT_TESTS not in sys.path:
    sys.path.insert(0, CONTRACT_TESTS)
