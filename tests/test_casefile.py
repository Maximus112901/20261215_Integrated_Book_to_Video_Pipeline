from random import Random

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from puzzlebook.config import load_config
from puzzlebook.core.pdf import register_fonts
from puzzlebook.puzzles.base import BODY_FONT, REGISTRY, Rect
from puzzlebook.puzzles.casefile import (
    CASE_FILE,
    CaseFileParams,
    clue_letters,
    missing_word_problem,
    reads_anywhere,
)
from puzzlebook.puzzles.wordsearch import PlacementError
from tests.demo_words import word_lists

PARAMS = CaseFileParams(size=13, difficulty="medium")
CLUE = "The purser was on deck"
MISSING = "LEDGER"


def make_case(index: int = 0, clue: str = CLUE, missing: str = MISSING) -> dict:
    return {"words": word_lists(5)[index], "missing_word": missing, "clue": clue}


def generate(seed: int = 1, **overrides):
    return CASE_FILE.generate(PARAMS, make_case(**overrides), Random(seed))


def covered_cells(puzzle) -> set[tuple[int, int]]:
    return {
        (p["row"] + p["dr"] * i, p["col"] + p["dc"] * i)
        for p in puzzle.data["placements"]
        for i in range(len(p["word"]))
    }


def test_registered_with_the_case_kind():
    assert REGISTRY["casefile"].content_spec.kind == "case"


@pytest.mark.parametrize("seed", range(1, 6))
def test_clue_fills_the_first_unused_cells_and_the_missing_word_is_absent(seed):
    puzzle = generate(seed)
    rows = puzzle.data["grid"]
    letters = clue_letters(CLUE)
    free = [
        (row, col)
        for row in range(len(rows))
        for col in range(len(rows))
        if (row, col) not in covered_cells(puzzle)
    ]
    # What a solver reads: the first N cells that no listed word covers.
    assert "".join(rows[row][col] for row, col in free[: len(letters)]) == letters
    assert [tuple(cell) for cell in puzzle.data["clue_cells"]] == free[: len(letters)]
    assert not reads_anywhere(rows, MISSING)
    assert MISSING in puzzle.data["words"]
    assert all(placement["word"] != MISSING for placement in puzzle.data["placements"])


def test_same_seed_is_identical_and_another_seed_differs():
    assert generate(3).model_dump() == generate(3).model_dump()
    assert generate(3).data["grid"] != generate(4).data["grid"]


@pytest.mark.parametrize(
    ("missing", "words_extra"),
    [("TRAIL", ["TRAILMIX"]), ("DIARTS", ["STRAID"]), ("TENT", [])],
)
def test_missing_word_that_the_grid_would_show_is_refused(missing, words_extra):
    words = ["TENT", "CAMPFIRE", *words_extra]
    assert missing_word_problem(words, missing)
    with pytest.raises(ValueError):
        CASE_FILE.generate(
            PARAMS, {"words": words, "missing_word": missing, "clue": CLUE}, Random(1)
        )


def test_bad_input_is_refused():
    with pytest.raises(ValueError, match="at least one letter"):
        generate(clue="1234 !?")
    with pytest.raises(ValueError, match="A-Z"):
        generate(missing="led ger7")
    with pytest.raises(ValueError, match="unique"):
        CASE_FILE.generate(
            PARAMS, {"words": ["TENT", "TENT"], "missing_word": MISSING, "clue": CLUE}, Random(1)
        )


def test_clue_longer_than_the_free_cells_fails_and_names_the_length():
    long_clue = "A" * 120
    with pytest.raises(PlacementError, match="120-letter"):
        CASE_FILE.generate(
            CaseFileParams(size=13, difficulty="medium", max_attempts=5),
            make_case(clue=long_clue),
            Random(1),
        )


def test_render_shows_the_missing_word_and_the_clue_and_embeds_fonts(tmp_path):
    register_fonts(load_config())
    puzzle = generate()
    path = tmp_path / "case.pdf"
    canvas = Canvas(str(path), pagesize=(400, 500), initialFontName=BODY_FONT)
    CASE_FILE.render(puzzle, canvas, Rect(20, 20, 360, 460), solution=False)
    canvas.showPage()
    CASE_FILE.render(puzzle, canvas, Rect(20, 20, 360, 460), solution=True)
    canvas.showPage()
    canvas.save()

    reader = PdfReader(str(path))
    puzzle_text = reader.pages[0].extract_text()
    solution_text = reader.pages[1].extract_text()
    assert MISSING in puzzle_text
    assert f"{len(clue_letters(CLUE))} letters" in puzzle_text
    assert f"Clue: {CLUE}" in solution_text
    for font in reader.pages[0]["/Resources"]["/Font"].values():
        font = font.get_object()
        descriptor = font.get("/FontDescriptor")
        if descriptor is None:  # composite font: the descriptor sits on the descendant
            descriptor = font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
        assert "/FontFile2" in descriptor.get_object()
