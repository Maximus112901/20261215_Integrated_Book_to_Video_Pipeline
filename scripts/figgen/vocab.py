"""The shared pose and expression vocabulary of every rig, read from assets/rigs (ADR 0040)."""

import tomllib
from pathlib import Path

RIGS_DIR = Path(__file__).resolve().parents[2] / "assets" / "rigs"


POSES_DIR = Path(__file__).resolve().parent / "poses"
EXTRA_KEYS = ("drop_thighs", "flat_feet", "shift", "facing")


def load_poses(path: Path = RIGS_DIR / "poses.toml") -> dict[str, dict]:
    """Each pose as {turns, hand_left, hand_right, front, ...}. A pose names only what it changes.
    A figgen pose may also carry drop_thighs, flat_feet, shift and facing (see poses/side.toml)."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        name: {
            "turns": dict(entry.get("turns", {})),
            "hand_left": entry.get("hand_left", "hand_left_open"),
            "hand_right": entry.get("hand_right", "hand_right_open"),
            "front": list(entry.get("front", [])),
            **{key: entry[key] for key in EXTRA_KEYS if key in entry},
        }
        for name, entry in data.items()
    }


def poses_for_view(view: str) -> dict[str, dict]:
    """The pose table of a view. The back view is the shared poses mirrored: its figure's right
    arm is on the right of the page, so every turn changes sign."""
    if view == "side":
        return load_poses(POSES_DIR / "side.toml")
    poses = load_poses()
    if view == "back":
        for pose in poses.values():
            pose["turns"] = {part: -angle for part, angle in pose["turns"].items()}
    return poses


def load_expressions(path: Path = RIGS_DIR / "expressions.toml") -> dict[str, dict[str, str]]:
    """Each expression as {eyes, brows, mouth}, naming one part of each group."""
    return tomllib.loads(path.read_text(encoding="utf-8"))
