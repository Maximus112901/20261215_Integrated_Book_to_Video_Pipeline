"""Word-list validation (FR-31). Returns every problem found; it never fixes a list silently."""

import re
from collections import Counter
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

from better_profanity import Profanity

from puzzlebook.config import ContentRules
from puzzlebook.puzzles.base import ContentSpec

_SEPARATORS = re.compile(r"[ \-]+")


@dataclass(frozen=True)
class WordEntry:
    display: str  # what a human reads: "CANDY CANE"
    grid: str  # what goes in the grid: "CANDYCANE"


def to_entry(display: str) -> WordEntry:
    cleaned = display.strip()
    return WordEntry(display=cleaned.upper(), grid=_SEPARATORS.sub("", cleaned).upper())


# A screen returns the reason an entry is rejected, or None. It sees the whole entry so it can
# check each word of a phrase as well as the joined grid form.
Screen = Callable[[WordEntry], str | None]


def _read_list(path: Path) -> list[str]:
    lines = (line.strip() for line in path.read_text(encoding="utf-8").splitlines())
    return [line for line in lines if line and not line.startswith("#")]


def load_trademark_screen(path: Path) -> Screen:
    """Exact match on the grid form. Substring matching would reject innocent words."""
    blocked = {to_entry(line).grid for line in _read_list(path)}

    def screen(entry: WordEntry) -> str | None:
        return "is on the trademark list" if entry.grid in blocked else None

    return screen


def load_profanity_screen(path: Path) -> Screen:
    """better-profanity plus the owner file (ADR 0009).

    In the file, `word` blocks an extra word and `-word` allows one the library flags. Matching is
    on whole words, so "CLASS" is safe; each word of a phrase and the joined form are both checked.
    """
    lines = _read_list(path)
    allowed = [line[1:].strip().lower() for line in lines if line.startswith("-")]
    extra = [line.lower() for line in lines if not line.startswith("-")]
    checker = Profanity()
    # custom_words would replace the library's own list, so the owner's words are added after.
    checker.load_censor_words(whitelist_words=allowed)
    checker.add_censor_words(extra)

    def screen(entry: WordEntry) -> str | None:
        candidates = [entry.grid, *_SEPARATORS.split(entry.display)]
        return (
            "is flagged as profanity" if any(map(checker.contains_profanity, candidates)) else None
        )

    return screen


def load_screens(root: Path, rules: ContentRules) -> list[Screen]:
    """The screens every door uses; `root` is the folder holding config.toml."""
    return [
        load_trademark_screen(root / rules.trademark_file),
        load_profanity_screen(root / rules.profanity_file),
    ]


def _entry_problems(
    entry: WordEntry, spec: ContentSpec, grid_size: int, screens: list[Screen] | None
) -> list[str]:
    """Reasons one entry cannot be used, without the entry's own text (callers add it)."""
    if not (entry.grid.isascii() and entry.grid.isalpha() and entry.grid.isupper()):
        return ["letters A-Z only (spaces and hyphens are allowed)"]
    problems = []
    longest_allowed = min(spec.max_len, grid_size)
    if not spec.min_len <= len(entry.grid) <= longest_allowed:
        problems.append(f"{len(entry.grid)} letters, needs {spec.min_len}-{longest_allowed}")
    for screen in screens or []:
        reason = screen(entry)
        if reason:
            problems.append(reason)
    return problems


@dataclass(frozen=True)
class Selection:
    kept: list[WordEntry]
    skipped: list[str]  # one line per entry left out, with the reason
    problems: list[str]  # why the list cannot be used at all; empty when `kept` is complete


def select_words(
    entries: list[WordEntry],
    spec: ContentSpec,
    grid_size: int,
    screens: list[Screen] | None,
    uses: Counter[str],
    max_word_repeats: int,
    spare_words: int,
) -> Selection:
    """The spare-word rule. Entries are read in order; an unusable one (bad, repeated in the list,
    or already at the repeat limit) is skipped and named. The first `per_puzzle` usable entries are
    kept and the rest are not needed. Nothing is edited: an entry is kept as sent or left out."""
    most = spec.per_puzzle + spare_words
    if not spec.per_puzzle <= len(entries) <= most:
        wanted = f"{spec.per_puzzle}" if not spare_words else f"{spec.per_puzzle} to {most}"
        # Entry problems too, so one pass shows the owner everything wrong with the list.
        problems = [f"expected {wanted} words, got {len(entries)}"]
        for entry in entries:
            reasons = _entry_problems(entry, spec, grid_size, screens)
            problems += [f"{entry.display!r}: {reason}" for reason in reasons]
        return Selection([], [], problems)
    kept: list[WordEntry] = []
    skipped: list[str] = []
    seen: set[str] = set()
    for entry in entries:
        if len(kept) == spec.per_puzzle:
            skipped.append(f"{entry.display!r}: not needed, the list was already full")
            continue
        reasons = _entry_problems(entry, spec, grid_size, screens)
        if not reasons and entry.grid in seen:
            reasons = ["appears twice in this list"]
        if not reasons and uses[entry.grid] >= max_word_repeats:
            reasons = [f"already in {uses[entry.grid]} puzzles; the limit is {max_word_repeats}"]
        if reasons:
            skipped.extend(f"{entry.display!r}: {reason}" for reason in reasons)
            continue
        seen.add(entry.grid)
        kept.append(entry)
    if len(kept) < spec.per_puzzle:
        problems = [f"only {len(kept)} of {spec.per_puzzle} entries were usable", *skipped]
        return Selection([], [], problems)
    return Selection(kept, skipped, [])


def validate_puzzle_list(
    entries: list[WordEntry],
    spec: ContentSpec,
    grid_size: int,
    screens: list[Screen] | None = None,
) -> list[str]:
    errors = []
    if len(entries) != spec.per_puzzle:
        errors.append(f"expected {spec.per_puzzle} words, got {len(entries)}")
    for entry in entries:
        reasons = _entry_problems(entry, spec, grid_size, screens)
        errors += [f"{entry.display!r}: {reason}" for reason in reasons]
    for grid_form, count in Counter(entry.grid for entry in entries).items():
        if count > 1:
            errors.append(f"{grid_form!r} appears {count} times in one puzzle")
    return errors


def validate_book_lists(
    lists: list[list[WordEntry]],
    spec: ContentSpec,
    grid_size: int,
    max_word_repeats: int,
    screens: list[Screen] | None = None,
) -> list[str]:
    errors = []
    for index, entries in enumerate(lists, start=1):
        errors += [
            f"puzzle {index}: {problem}"
            for problem in validate_puzzle_list(entries, spec, grid_size, screens)
        ]
    # A set per puzzle, so an in-puzzle duplicate (already reported) is not counted twice here.
    uses = Counter(grid for entries in lists for grid in {entry.grid for entry in entries})
    for grid_form, count in sorted(uses.items()):
        if count > max_word_repeats:
            errors.append(f"{grid_form!r} is in {count} puzzles; the limit is {max_word_repeats}")
    return errors
