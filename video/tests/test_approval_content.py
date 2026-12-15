"""What an approval covers besides the spec bytes: the words and grids the spec uses."""

import dataclasses
import json

import pytest
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.approval_content import content_digest, used_puzzles

SIZES = frozenset({12, 13, 15, 17})


@pytest.fixture(scope="module")
def book():
    text = (PACKS / "story_v2.video_pack.json").read_text(encoding="utf-8")
    return parse_pack(text, video_grid_sizes=SIZES)


def _spec(**fields) -> str:
    return json.dumps({"mode": "case_file", "book_slug": "story_fixture", **fields})


def test_a_case_spec_uses_the_puzzles_of_its_mystery(book):
    used = used_puzzles(_spec(mystery=1), book)
    assert used and all(puzzle.case.mystery == 1 for puzzle in used)


def test_a_quiz_spec_uses_the_puzzles_of_the_grids_it_names(book):
    grid_id = book.puzzles[2].grids[0].grid_id
    used = used_puzzles(_spec(rounds=[{"grid_id": grid_id}]), book)
    assert [puzzle.position for puzzle in used] == [book.puzzles[2].position]


def test_the_digest_follows_the_used_puzzles_only(book):
    spec = _spec(mystery=1)
    first = content_digest(spec, book)
    assert first == content_digest(spec, book)

    other = dataclasses.replace(book.puzzles[-1], words=(*book.puzzles[-1].words[:-1], "CHANGED"))
    elsewhere = dataclasses.replace(book, puzzles=(*book.puzzles[:-1], other))
    assert content_digest(_spec(rounds=[]), elsewhere) == content_digest(_spec(rounds=[]), book)

    puzzle = used_puzzles(spec, book)[0]
    grid = dataclasses.replace(
        puzzle.grids[0], rows=("Z" * puzzle.grids[0].size,) * puzzle.grids[0].size
    )
    edited = dataclasses.replace(puzzle, grids=(grid, *puzzle.grids[1:]))
    changed = dataclasses.replace(
        book, puzzles=tuple(edited if item is puzzle else item for item in book.puzzles)
    )
    assert content_digest(spec, changed) != first
