"""What a spec approval covers besides the spec bytes: the book content the spec uses (ADR 0005).

A spec can stay the same while a new export changes a word list or a grid. The approval records a
digest of the puzzles that the spec uses, so that change needs a new approval.
"""

import hashlib
import json

from pack_contract.book import Book, Puzzle
from pack_contract.errors import PackError
from pack_contract.strict_json import loads_strict

from kdp_longform.application.printed_grid_cap import _grid_ids


def used_puzzles(spec_text: str, book: Book) -> list[Puzzle]:
    """The puzzles of the spec's mystery, and every puzzle that holds a grid the spec names."""
    data = loads_strict(spec_text)
    if not isinstance(data, dict):
        raise PackError("$", "a spec is an object")
    named = set(_grid_ids(data))
    mystery = data.get("mystery")
    return [
        puzzle
        for puzzle in book.puzzles
        if (puzzle.case is not None and puzzle.case.mystery == mystery)
        or named & {grid.grid_id for grid in puzzle.grids}
    ]


def _puzzle_form(puzzle: Puzzle) -> dict:
    return {
        "position": puzzle.position,
        "type": puzzle.type,
        "words": list(puzzle.words),
        "case": None
        if puzzle.case is None
        else [puzzle.case.mystery, puzzle.case.missing_word, puzzle.case.clue],
        "grids": [
            {
                "id": grid.grid_id,
                "rows": list(grid.rows),
                "placements": [
                    [item.word, item.row, item.col, item.dr, item.dc] for item in grid.placements
                ],
            }
            for grid in puzzle.grids
        ],
    }


def content_digest(spec_text: str, book: Book) -> str:
    """SHA-256 of the used puzzles in one fixed JSON form: sorted keys, no spaces [11]."""
    forms = [_puzzle_form(puzzle) for puzzle in used_puzzles(spec_text, book)]
    text = json.dumps(forms, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()
