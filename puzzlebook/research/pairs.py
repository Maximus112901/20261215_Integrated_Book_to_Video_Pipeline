"""Draws new niche pairs from the stored themes and keeps them in a ledger (ADR 0039).

The ledger is a Markdown table that people also write in (verdict, search check), so a draw only
appends rows. It never rewrites a line, and it refuses a table it cannot read, because a row it
skipped would let a pair be drawn twice. A random pair is an idea to check, not a finding.
"""

import random
import re
from dataclasses import dataclass
from itertools import combinations
from pathlib import Path

from puzzlebook.research.snapshot import keyword_key
from puzzlebook.research.themes import ThemeFile

_COLUMNS = ("#", "Pair", "Chart positions", "Drawn", "Verdict", "Search check")
_NEW_LEDGER = """# Niche pair ledger

Pairs drawn from chart themes by `research pairs`. A draw only adds rows. Write the verdict and the
search check by hand. Keep this file to one table, and write a bar inside a cell as `\\|`.
A pair is an untested idea.

| # | Pair | Chart positions | Drawn | Verdict | Search check |
|---|---|---|---|---|---|
"""
_CELL_BREAK = re.compile(r"(?<!\\)\|")
# Editors that tidy tables write `| --- |` or `|:---|`.
_SEPARATOR = re.compile(r"\|[ :|]*-[ :|-]*$")
_CHART_SHORT = {"best_sellers": "BS", "new_releases": "NR"}


def _key(name: str) -> str:
    """ "boarding-school" and "Boarding School" are one theme."""
    return keyword_key(name.replace("-", " "))


@dataclass(frozen=True)
class Theme:
    name: str
    positions: str  # "BS 2 Books, NR 1 Books (2026-12-04)", from the newest capture


@dataclass(frozen=True)
class Draw:
    pairs: list[tuple[Theme, Theme]]
    left: int  # pairs still never drawn after this draw
    rows: list[str]


def collect_themes(files: list[ThemeFile]) -> list[Theme]:
    """One theme per folded name, sorted so the same files always give the same draw."""
    seen: dict[str, tuple[str, str, set[tuple[str, int, str]]]] = {}
    for record in files:
        for entry in record.themes:
            key = _key(entry.theme)
            place = (_CHART_SHORT[entry.chart], entry.position, entry.category.strip())
            name, captured, places = seen.get(key, (" ".join(entry.theme.split()), "", set()))
            if record.captured > captured:
                captured, places = record.captured, set()
            if record.captured == captured:
                places.add(place)
            seen[key] = (name, captured, places)
    themes = []
    for key in sorted(seen):
        name, captured, places = seen[key]
        listed = ", ".join(
            f"{chart} {position} {category}" for chart, position, category in sorted(places)
        )
        themes.append(Theme(name.lower(), f"{listed} ({captured})"))
    return themes


def _ledger_rows(lines: list[str]) -> tuple[int, set[frozenset[str]], int]:
    """Return (line index where new rows go, pairs already drawn, highest row number)."""
    starts = [
        index
        for index, line in enumerate(lines)
        if tuple(cell.strip() for cell in line.split("|")[1:-1]) == _COLUMNS
    ]
    if (
        len(starts) != 1
        or starts[0] + 1 >= len(lines)
        or not _SEPARATOR.match(lines[starts[0] + 1].strip())
    ):
        raise ValueError(f"the ledger needs one table headed {' | '.join(_COLUMNS)}")
    index = starts[0] + 2
    drawn: set[frozenset[str]] = set()
    highest = 0
    while index < len(lines) and lines[index].startswith("|"):
        cells = [cell.strip() for cell in _CELL_BREAK.split(lines[index].strip())[1:-1]]
        halves = [_key(half) for half in cells[1].split("+")] if len(cells) > 1 else []
        number = cells[0] if cells else ""
        bad_pair = len(halves) != 2 or not all(halves)
        if len(cells) != len(_COLUMNS) or bad_pair or not number.isdigit():
            raise ValueError(f"the ledger's line {index + 1} is not a pair row; fix it by hand")
        drawn.add(frozenset(halves))
        highest = max(highest, int(number))
        index += 1
    for later in range(index, len(lines)):
        if lines[later].lstrip().startswith("|"):
            raise ValueError(
                f"the ledger's line {later + 1} is a table row apart from the table; join them"
            )
    return index, drawn, highest


def _contains(first: str, second: str) -> bool:
    """ "ghost" with "ghost dog" is one idea, not a pair."""
    first_words, second_words = set(_key(first).split()), set(_key(second).split())
    return first_words <= second_words or second_words <= first_words


def draw_pairs(ledger: Path, themes: list[Theme], count: int, seed: int, today: str) -> Draw:
    """Append up to `count` pairs never drawn before, using each theme at most once."""
    if count < 1:
        raise ValueError("--count must be at least 1")
    if ledger.exists():
        # newline="" keeps the file's own line endings, which Git may set to CRLF on Windows.
        with ledger.open(encoding="utf-8", newline="") as handle:
            text = handle.read()
    else:
        text = _NEW_LEDGER
    ending = "\r\n" if "\r\n" in text else "\n"
    lines = text.split(ending)
    insert_at, drawn, highest = _ledger_rows(lines)

    candidates = [
        (first, second)
        for first, second in combinations(themes, 2)
        if not _contains(first.name, second.name)
        and frozenset((_key(first.name), _key(second.name))) not in drawn
    ]
    random.Random(seed).shuffle(candidates)
    pairs: list[tuple[Theme, Theme]] = []
    used: set[str] = set()
    for first, second in candidates:
        if len(pairs) == count:
            break
        if first.name not in used and second.name not in used:
            pairs.append((first, second))
            used |= {first.name, second.name}

    rows = [
        f"| {highest + number} | {first.name} + {second.name} "
        f"| {first.positions}; {second.positions} | {today}, seed {seed} |  |  |"
        for number, (first, second) in enumerate(pairs, 1)
    ]
    if rows:
        lines[insert_at:insert_at] = rows
        ledger.parent.mkdir(parents=True, exist_ok=True)
        with ledger.open("w", encoding="utf-8", newline="") as handle:
            handle.write(ending.join(lines))
    return Draw(pairs, len(candidates) - len(pairs), rows)
