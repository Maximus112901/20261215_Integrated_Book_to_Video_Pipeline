"""Reads file times for the stage status."""

from pathlib import Path


class RepositoryStageFiles:
    def __init__(self, root: Path) -> None:
        self._root = root

    def newest_modified(self, patterns: tuple[str, ...]) -> float | None:
        times = [
            path.stat().st_mtime
            for pattern in patterns
            for path in self._root.glob(pattern)
            if path.is_file()
        ]
        return max(times, default=None)
