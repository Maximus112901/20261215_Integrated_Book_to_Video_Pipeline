"""What format 3 adds to a pack (ADR 0017). The file is untrusted and nothing is repaired.

A case pack repeats some of its story in the `case` block. The two must agree, because a
difference would mean that one of them is wrong and the tool cannot tell which.
"""

import re
from collections.abc import Sequence

from kdp_longform.application.strict_json import ObjectReader
from kdp_longform.domain.book import Puzzle
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.story import CaseNotes, Mystery, SuspectNote

# The link reaches a video description, so only the one form the factory writes is accepted.
AMAZON_URL_PATTERN = re.compile(r"^https://www\.amazon\.com/dp/[A-Z0-9]{10}$")
CHAPTER_KINDS = ("opening", "puzzle", "reveal")
NOTE_TEXTS = ("setting", "mood", "era", "motif")
SUSPECT_TEXTS = ("age", "clothing", "feature", "head", "body", "colour")


def parse_case_block(
    reader: ObjectReader, mystery: Mystery, puzzles: Sequence[Puzzle], mystery_count: int
) -> tuple[int, CaseNotes]:
    """Check `case` against the story and the puzzles. Return how many cases are book-only, and
    the owner's notes."""
    where = reader.path
    number = reader.integer("number", minimum=1)
    if number != mystery.number:
        raise PackError(f"{where}.number", f"is {number}, the story holds mystery {mystery.number}")
    if number > mystery_count:
        raise PackError(f"{where}.number", f"the book has {mystery_count} mysteries")
    remaining = reader.integer("book_only_remaining", minimum=0, maximum=mystery_count - 1)
    notes = _parse_notes(reader.object("notes"), mystery)

    own = sorted(puzzles, key=lambda puzzle: puzzle.position)
    if any(puzzle.case is None or puzzle.case.mystery != number for puzzle in own):
        raise PackError("$.puzzles", f"a case pack holds only the puzzles of case {number}")
    if reader.texts("clues") != [puzzle.case.clue for puzzle in own]:
        raise PackError(f"{where}.clues", "differ from the clues of the puzzles")

    solution = reader.object("solution")
    for key, expected in (
        ("culprit", mystery.solution.culprit),
        ("place", mystery.solution.place),
        ("item", mystery.solution.item),
    ):
        if solution.text(key) != expected:
            raise PackError(f"{solution.path}.{key}", "differs from the story's solution")
    solution.finish()

    _check_chapters(reader.objects("chapters"), own, f"{where}.chapters")
    reader.finish()
    return remaining, notes


def _parse_notes(notes: ObjectReader, mystery: Mystery) -> CaseNotes:
    """The owner's notes. Each field is optional."""
    texts = {key: notes.optional_text(key) or "" for key in NOTE_TEXTS}
    rooms = tuple(notes.texts("rooms")) if notes.has("rooms") else ()
    suspects = []
    for suspect in notes.optional_objects("suspects"):
        name = suspect.text("name")
        if name not in mystery.suspects:
            raise PackError(f"{suspect.path}.name", f"{name!r} is not a suspect of the case")
        details = {key: suspect.optional_text(key) or "" for key in SUSPECT_TEXTS}
        suspects.append(SuspectNote(name, **details))
        suspect.finish()
    notes.finish()
    return CaseNotes(**texts, rooms=rooms, suspects=tuple(suspects))


def _check_chapters(chapters: list[ObjectReader], own: Sequence[Puzzle], where: str) -> None:
    listed = []
    for chapter in chapters:
        if chapter.choice("kind", CHAPTER_KINDS) == "puzzle":
            listed.append(chapter.integer("puzzle", minimum=1))
            if chapter.has("title"):
                chapter.text("title", allow_empty=True)
            chapter.text("clue")
        chapter.optional_text("text")
        chapter.finish()
    if listed != [puzzle.position for puzzle in own]:
        raise PackError(where, "its puzzle chapters differ from the puzzles")
