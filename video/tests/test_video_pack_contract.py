"""The factory's fixtures are the contract. A change to one must break a test here, loudly."""

import hashlib
import json
from pathlib import Path

import pytest

from kdp_longform.application.pack_parser import parse_pack

FOLDER = Path(__file__).parent / "fixtures" / "video_pack"
SMALL = FOLDER / "small.video_pack.json"
STORY = FOLDER / "story.video_pack.json"
# Byte copies of the factory's own fixtures. Update a value only with a new copy.
PINNED_SHA256 = {
    SMALL: "07ec4f18ba6589ee50187abdef59bbbe4512f2cced3bd5dc3915cdba4636724e",
    STORY: "234f8436d6a4096e889a760a3ea21cd79981cf0d4cde4e77911207585a495d12",
}
SIZES = frozenset({12, 13, 15, 17})


def load(path):
    return parse_pack(path.read_text(encoding="utf-8"), video_grid_sizes=SIZES)


@pytest.mark.parametrize("path", PINNED_SHA256, ids=lambda path: path.name)
def test_sample_file_is_unchanged(path):
    actual = hashlib.sha256(path.read_bytes()).hexdigest()
    assert actual == PINNED_SHA256[path], (
        "contract change: the sample differs from the pinned copy. "
        "Copy the new sample, review the format change, then update PINNED_SHA256 on purpose."
    )


@pytest.mark.parametrize("path", PINNED_SHA256, ids=lambda path: path.name)
def test_sample_has_the_factory_byte_form(path):
    raw = path.read_bytes()
    assert b"\r" not in raw, "the factory writes LF line endings"

    def require_sorted(pairs):
        keys = [key for key, _ in pairs]
        assert keys == sorted(keys), f"keys are not sorted: {keys}"
        return dict(pairs)

    def reject_constant(name):
        raise AssertionError(f"{name} must not appear")

    json.loads(
        raw.decode("utf-8"),
        object_pairs_hook=require_sorted,
        parse_constant=reject_constant,
    )


def test_plain_sample_loads_and_warns_about_the_cover_licence():
    book = load(SMALL)
    [licence_warning] = book.warnings
    assert licence_warning.startswith("$.assets.cover_pdf.licence: null")
    assert book.slug == "fixture"
    assert book.story is None
    assert [puzzle.case for puzzle in book.puzzles] == [None, None]
    assert [asset.role for asset in book.assets] == ["cover_pdf"]
    assert book.assets[0].licence_path is None


def test_story_sample_loads_with_no_warnings():
    book = load(STORY)
    assert book.warnings == ()
    assert book.slug == "story_fixture"
    assert [puzzle.position for puzzle in book.puzzles] == [1, 2, 3, 4]
    assert book.skipped_grid_ids == ()


@pytest.mark.parametrize("path", PINNED_SHA256, ids=lambda path: path.name)
def test_sample_grids_follow_the_documented_set(path):
    for puzzle in load(path).puzzles:
        sizes = sorted(grid.size for grid in puzzle.grids if grid.source == "video")
        assert sizes == [12, 13, 15, 17]
        assert [grid.source for grid in puzzle.grids].count("print") == 1


def test_case_file_puzzle_has_a_word_with_no_placement():
    puzzle = load(STORY).puzzles[0]
    placed = {item.display for item in puzzle.grids[0].placements}
    assert set(puzzle.words) - placed == {puzzle.case.missing_word}


def test_story_sample_assets_are_flattened_with_roles():
    roles = [asset.role for asset in load(STORY).assets]
    assert roles == ["cover_pdf", "cover_art", "case_art[0]", "case_art[1]"]


def test_story_sample_mysteries_match_their_puzzles():
    book = load(STORY)
    assert [puzzle.case.mystery for puzzle in book.puzzles] == [1, 1, 2, 2]
    for mystery in book.story.mysteries:
        own = [puzzle for puzzle in book.puzzles if puzzle.case.mystery == mystery.number]
        assert [puzzle.case.missing_word for puzzle in own] == list(mystery.missing_words)
        assert mystery.opening and mystery.reveal
        assert len(mystery.beats) == len(own)
