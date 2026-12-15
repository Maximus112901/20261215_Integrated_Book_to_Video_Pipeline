from random import Random

import pytest

from puzzlebook.core.seeds import ornament_seed, puzzle_seed
from puzzlebook.core.text_art import Ornaments, diamond, divider, pick_ornaments


def test_same_seed_gives_the_same_ornaments():
    first = pick_ornaments(Random(ornament_seed(7)))
    assert first == pick_ornaments(Random(ornament_seed(7)))


def test_ornament_stream_is_separate_from_puzzle_seeds():
    assert ornament_seed(7) not in {puzzle_seed(7, 0, index) for index in range(200)}


@pytest.mark.parametrize("center", ["*", "<>"])
@pytest.mark.parametrize("cells", [7, 20, 41])
def test_divider_fits_and_mirrors(center, cells):
    (row,) = divider(Ornaments("-=", center, "*"), cells)
    assert len(row) <= cells
    left, right = row.split(f" {center} ")
    assert right == left[::-1]
    assert row.isascii()


def test_diamond_is_square_and_symmetric():
    rows = diamond(Ornaments("-", "*", "o"), 3)
    assert len(rows) == 7 and all(len(row) == 7 for row in rows)
    assert rows == rows[::-1]
    assert all(row == row[::-1] for row in rows)


def test_too_small_art_is_refused():
    with pytest.raises(ValueError):
        divider(Ornaments("-", "*", "*"), 4)
    with pytest.raises(ValueError):
        diamond(Ornaments("-", "*", "*"), 0)
