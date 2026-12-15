from random import Random

import pytest

import puzzlebook.puzzles  # noqa: F401  (registers the plugin)
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.puzzles.wordsearch import PlacementError, WordSearchParams

WORDS = ["TENT", "CAMPFIRE", "LANTERN", "COMPASS", "HIKING", "MARSHMALLOW", "BACKPACK", "TRAIL"]
PLUGIN = REGISTRY["wordsearch"]


def build(seed=1, words=WORDS, **overrides):
    params = WordSearchParams(**overrides)
    return PLUGIN.generate(params, words, Random(seed))


def read_word(grid, placement):
    return "".join(
        grid[placement["row"] + placement["dr"] * i][placement["col"] + placement["dc"] * i]
        for i in range(len(placement["word"]))
    )


@pytest.mark.parametrize("difficulty", ["easy", "medium", "hard"])
def test_every_word_is_placed_and_matches_the_grid(difficulty):
    puzzle = build(difficulty=difficulty)
    placed = {placement["word"] for placement in puzzle.data["placements"]}
    assert placed == set(WORDS)
    for placement in puzzle.data["placements"]:
        assert read_word(puzzle.data["grid"], placement) == placement["word"]


def test_grid_is_square_and_only_uppercase_letters():
    grid = build(size=12).data["grid"]
    assert len(grid) == 12
    assert all(len(row) == 12 and row.isascii() and row.isupper() for row in grid)


def test_same_seed_gives_same_puzzle_and_other_seed_differs():
    assert build(seed=7).data == build(seed=7).data
    assert build(seed=7).data != build(seed=8).data


def test_easy_uses_only_right_and_down():
    puzzle = build(difficulty="easy")
    assert {(item["dr"], item["dc"]) for item in puzzle.data["placements"]} <= {(0, 1), (1, 0)}


def test_input_order_does_not_change_the_puzzle():
    assert build(words=WORDS).data == build(words=list(reversed(WORDS))).data


def test_impossible_list_raises_instead_of_looping():
    crowded = [f"{letter}{letter}{letter}{letter}" for letter in "ABCDEFGHIJKLMNOP"]
    # Must stay a ValueError: the web page and the CLI only catch that to show the message.
    with pytest.raises(ValueError) as caught:
        build(size=4, words=crowded, max_attempts=3)
    assert isinstance(caught.value, PlacementError)


@pytest.mark.parametrize(
    ("words", "size"),
    [([], 15), (["tent"], 15), (["TE1NT"], 15), (["TENT", "TENT"], 15), (["CAMPFIRE"], 5)],
)
def test_bad_words_are_rejected(words, size):
    with pytest.raises(ValueError):
        build(words=words, size=size)


def test_phrase_is_placed_without_spaces_but_listed_with_them():
    words = [*WORDS[:-1], "CANDY CANE"]
    puzzle = build(words=words)
    placed = {placement["word"] for placement in puzzle.data["placements"]}
    assert "CANDYCANE" in placed
    assert "CANDY CANE" in puzzle.data["words"]
