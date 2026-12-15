"""Runs the two projects as child processes, so neither imports the other (ADR 0005).

The status codes are the book's and the video project's own. A change there needs a change here,
and the tests of this module name them.
"""

import os
import subprocess
import sys
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from factory.domain.sync import ImportOutcome, WriteOutcome

# `puzzlebook video-pack` exits 3 when it wrote some packs and held others.
BOOK_HELD_STATUS = 3


@dataclass(frozen=True)
class ChildResult:
    status: int
    output: str


Runner = Callable[[Sequence[str], Path], ChildResult]


def run_child(command: Sequence[str], folder: Path) -> ChildResult:
    """Run a command, show its output, and return it. The output is UTF-8, whatever the console."""
    environment = {**os.environ, "PYTHONIOENCODING": "utf-8"}
    done = subprocess.run(  # noqa: S603 - the command is built here from a checked slug
        list(command),
        cwd=folder,
        env=environment,
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    for text, stream in ((done.stdout, sys.stdout), (done.stderr, sys.stderr)):
        if text:
            print(text, end="" if text.endswith("\n") else "\n", file=stream)
    return ChildResult(done.returncode, done.stdout + done.stderr)


class ChildPackWriter:
    def __init__(self, root: Path, run: Runner = run_child) -> None:
        self._root = root
        self._run = run

    def write(self, slug: str) -> WriteOutcome:
        command = ["uv", "run", "--directory", "book", "puzzlebook", "video-pack", "--book", slug]
        status = self._run(command, self._root).status
        if status == 0:
            return WriteOutcome.WRITTEN
        return WriteOutcome.HELD if status == BOOK_HELD_STATUS else WriteOutcome.FAILED


class ChildPackImporter:
    def __init__(self, root: Path, run: Runner = run_child) -> None:
        self._root = root
        self._run = run

    def pack_path(self, slug: str) -> Path:
        """The case folder of a case book, or the one pack file of a book with no cases."""
        folder = self._root / "book" / "out" / slug
        cases = folder / "video_pack"
        return cases if cases.is_dir() else folder / "video_pack.json"

    def import_book(self, slug: str) -> ImportOutcome:
        pack = self.pack_path(slug)
        command = ["uv", "run", "--directory", "video", "kdp_longform", "import-book", str(pack)]
        result = self._run([*command, "--sync"], self._root)
        if result.status != 0:
            return ImportOutcome.FAILED
        return ImportOutcome.UNCHANGED if "unchanged" in result.output else ImportOutcome.IMPORTED
