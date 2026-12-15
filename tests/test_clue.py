import pytest

from kdp_longform.domain.book import Grid, Placement, grid_form
from kdp_longform.domain.clue import (
    check_case_grid,
    clue_cells,
    clue_letters,
    reads_anywhere,
    unused_cells,
)

# CAT covers the top row. The unused cells then read "HI OX" and two fillers.
ROWS = ("CAT", "HIO", "XQZ")
CAT = Placement("CAT", "CAT", 0, 0, 0, 1)
WORDS = ("CAT", "DOG")


def grid(rows=ROWS, placements=(CAT,)):
    return Grid("p1-print", "print", len(rows), "easy", 1, rows, placements)


def test_clue_letters_drop_spaces_and_punctuation():
    assert clue_letters("Hi, o'x!") == "HIOX"


def test_unused_cells_run_in_reading_order():
    assert unused_cells(grid()) == [(1, 0), (1, 1), (1, 2), (2, 0), (2, 1), (2, 2)]


def test_clue_cells_are_exactly_the_first_unused_cells():
    assert clue_cells(grid(), "Hi ox.") == ((1, 0), (1, 1), (1, 2), (2, 0))


def test_clue_may_fill_every_unused_cell():
    assert len(clue_cells(grid(), "Hioxqz")) == 6


def test_clue_skips_cells_a_diagonal_word_covers():
    diagonal = Placement("CIZ", "CIZ", 0, 0, 1, 1)
    assert clue_cells(grid(placements=(diagonal,)), "ATH") == ((0, 1), (0, 2), (1, 0))


@pytest.mark.parametrize(
    "clue, expected",
    [("Hi at.", "spell"), ("Hioxqza", "needs 7 unused cells"), ("...", "no letters")],
)
def test_wrong_clue_is_refused(clue, expected):
    with pytest.raises(ValueError, match=expected):
        clue_cells(grid(), clue)


@pytest.mark.parametrize("word", ["CAT", "TAC", "CHX", "XHC", "CIZ", "ZIC", "TIX", "XIT"])
def test_word_is_found_in_every_direction(word):
    assert reads_anywhere(ROWS, word)


@pytest.mark.parametrize("word", ["CATS", "DOG", "CHO"])
def test_absent_word_is_not_found(word):
    assert not reads_anywhere(ROWS, word)


def test_good_case_grid_passes():
    check_case_grid(grid(), WORDS, "DOG", "Hi ox.")


@pytest.mark.parametrize(
    "words, missing, expected",
    [
        (WORDS, "EMU", "not in the puzzle's words"),
        (WORDS, "CAT", "has a placement"),
        (("CAT", "DOG", "EMU"), "DOG", "words with no placement: EMU"),
        (("CAT", "HIO"), "HIO", "reads in the grid"),
        (("CAT", "H-I O"), "H-I O", "reads in the grid"),
        (("CAT", "H.I.O"), "H.I.O", "must be letters A-Z"),
        (("CAT", "-"), "-", "must be letters A-Z"),
    ],
)
def test_bad_missing_word_is_refused(words, missing, expected):
    with pytest.raises(ValueError, match=expected):
        check_case_grid(grid(), words, missing, "Hi ox.")


def test_grid_form_drops_spaces_and_hyphens_like_the_factory():
    assert grid_form("x-ray  tube") == "XRAYTUBE"
