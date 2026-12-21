"""The shared pose and expression vocabulary of every rig, read from assets/rigs (ADR 0040)."""

import tomllib
from pathlib import Path

RIGS_DIR = Path(__file__).resolve().parents[2] / "assets" / "rigs"


def load_poses(path: Path = RIGS_DIR / "poses.toml") -> dict[str, dict]:
    """Each pose as {turns, hand_left, hand_right, front}. A pose names only what it changes."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {
        name: {
            "turns": dict(entry.get("turns", {})),
            "hand_left": entry.get("hand_left", "hand_left_open"),
            "hand_right": entry.get("hand_right", "hand_right_open"),
            "front": list(entry.get("front", [])),
        }
        for name, entry in data.items()
    }


def load_expressions(path: Path = RIGS_DIR / "expressions.toml") -> dict[str, dict[str, str]]:
    """Each expression as {eyes, brows, mouth}, naming one part of each group."""
    return tomllib.loads(path.read_text(encoding="utf-8"))
