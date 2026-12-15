"""Path guards for the art review scripts: nothing here may touch the owner's real data."""

import sys
from pathlib import Path

from puzzlebook.config import DEFAULT_CONFIG_PATH, load_config

REPO = DEFAULT_CONFIG_PATH.parent.resolve()


def readable(path: Path | str) -> Path:
    """A file to read: anything but the real book database and the real out/ folder."""
    resolved = Path(path).resolve()
    database = (REPO / load_config().storage.database).resolve()
    if resolved == database or resolved.is_relative_to(REPO / "out"):
        sys.exit(f"Refused: {resolved} is real project data; copy it to a scratch folder first")
    return resolved


def writable(path: Path | str) -> Path:
    """A file or folder that may be written: under previews/ (ADR 0025) or outside the
    repository."""
    resolved = Path(path).resolve()
    if resolved.is_relative_to(REPO) and (REPO / "previews") not in resolved.parents:
        sys.exit(f"Refused: {resolved} is inside the repository; use previews/ or a scratch folder")
    return resolved
