"""Case file plugin (ADR 0019, items 1 and 2): a word search with one word missing from the grid
and a hidden clue written into the cells no word uses.

It reuses the word search placement code and leaves wordsearch.py alone, so books already built
rebuild byte-identically (NFR-2).
"""

import re
import string
from random import Random

from pydantic import BaseModel
from reportlab.lib.utils import simpleSplit

from puzzlebook.puzzles.base import BODY_FONT, ContentSpec, Puzzle, Rect, register
from puzzlebook.puzzles.framed import FrameText, draw_framed, framed_side
from puzzlebook.puzzles.wordsearch import (
    DIRECTIONS_BY_DIFFICULTY,
    WORD_SEARCH,
    PlacementError,
    WordSearchParams,
    _grid_form,
    _try_place_all,
    _validate_words,
)

ALL_DIRECTIONS = DIRECTIONS_BY_DIFFICULTY["hard"]
CAPTION_GAP_PT = 3
# Placeholder wording: story packs own page wording later (ADR 0019, item 8).
PUZZLE_CAPTION = (
    "Hidden clue: {count} letters. Read the cells no word uses, row by row, left to right."
)
SOLUTION_CAPTION = "Missing word: {word}. Clue: {clue}"
# Shorter on the large print page, so the bar stays one line and the grid stays large.
FRAMED_CAPTION = "Hidden clue, {count} letters: read the unused cells by rows."
FRAMED_LEGEND = "Found words are shaded. Circles spell the clue."


class CaseFileParams(WordSearchParams):
    caption_pt: float = 8.0  # from the pipeline, like the word list size (ADR 0035)


class CasePuzzleContent(BaseModel):
    words: list[str]
    missing_word: str
    clue: str


def clue_letters(clue: str) -> str:
    """The clue as it goes into the grid: letters only, upper case."""
    return re.sub(r"[^A-Za-z]", "", clue).upper()


def missing_word_problem(words: list[str], missing_word: str) -> str | None:
    """Why this missing word cannot work with these grid words, or None.

    Also used by check-cases later, so a bad pair is refused before anything is saved."""
    missing = _grid_form(missing_word)
    if not (missing.isascii() and missing.isalpha() and missing.isupper()):
        return f"Missing word {missing_word!r} must be letters A-Z only"
    for word in words:
        form = _grid_form(word)
        if form == missing:
            return f"Missing word {missing_word!r} is also in the grid words"
        # A grid word that holds it (TRAIL in TRAILMIX), read either way, would always show it.
        if missing in form or missing[::-1] in form:
            return f"Missing word {missing_word!r} appears inside the grid word {word!r}"
    return None


def _unused_cells(grid: list[list[str]]) -> list[tuple[int, int]]:
    """Cells no word covers, in reading order (row by row, left to right)."""
    return [
        (row, col) for row, cells in enumerate(grid) for col, cell in enumerate(cells) if cell == ""
    ]


def reads_anywhere(rows: list[str], word: str) -> bool:
    """True if the word reads in any of the 8 directions, wherever it sits."""
    size = len(rows)
    for row in range(size):
        for col in range(size):
            for d_row, d_col in ALL_DIRECTIONS:
                end_row, end_col = row + d_row * (len(word) - 1), col + d_col * (len(word) - 1)
                if not (0 <= end_row < size and 0 <= end_col < size):
                    continue
                if all(
                    rows[row + d_row * i][col + d_col * i] == letter
                    for i, letter in enumerate(word)
                ):
                    return True
    return False


def _frame_text(data: dict) -> FrameText:
    return FrameText(
        caption=FRAMED_CAPTION.format(count=len(data["clue_cells"])),
        answer=SOLUTION_CAPTION.format(word=data["missing_word"], clue=data["clue"]),
        legend=FRAMED_LEGEND,
    )


class CaseFile:
    id = "casefile"
    name = "Case File Word Search"
    content_spec = ContentSpec(kind="case", per_puzzle=15, min_len=4, max_len=12)
    params_model = CaseFileParams
    puzzles_per_page = WORD_SEARCH.puzzles_per_page
    solutions_per_page = WORD_SEARCH.solutions_per_page

    def generate(
        self, params: CaseFileParams, content: CasePuzzleContent | dict | None, rng: Random
    ) -> Puzzle:
        if content is None:
            raise ValueError("A case file puzzle needs words, a missing word and a clue")
        case = CasePuzzleContent.model_validate(content)
        displays = {_grid_form(entry): entry for entry in case.words}
        grid_words = list(displays)
        _validate_words(grid_words, params.size)
        if len(grid_words) != len(case.words):
            raise ValueError("Words must be unique within a puzzle")
        problem = missing_word_problem(case.words, case.missing_word)
        if problem:
            raise ValueError(problem)
        letters = clue_letters(case.clue)
        if not letters:
            raise ValueError("The clue needs at least one letter")

        missing = _grid_form(case.missing_word)
        ordered = sorted(grid_words, key=lambda word: (-len(word), word))
        directions = DIRECTIONS_BY_DIFFICULTY[params.difficulty]
        too_few_cells = missing_appeared = 0
        for _ in range(params.max_attempts):
            result = _try_place_all(ordered, params.size, directions, rng)
            if result is None:
                continue
            grid, placements = result
            clue_cells = _unused_cells(grid)[: len(letters)]
            if len(clue_cells) < len(letters):
                too_few_cells += 1
                continue
            for (row, col), letter in zip(clue_cells, letters, strict=True):
                grid[row][col] = letter
            filled = [
                "".join(cell or rng.choice(string.ascii_uppercase) for cell in row) for row in grid
            ]
            if reads_anywhere(filled, missing):
                missing_appeared += 1
                continue
            return Puzzle(
                type_id=self.id,
                seed=0,
                params=params.model_dump(),
                data={
                    "grid": filled,
                    "placements": placements,
                    "words": [displays[word] for word in ordered] + [case.missing_word],
                    "missing_word": case.missing_word,
                    "clue": case.clue,
                    "clue_cells": [list(cell) for cell in clue_cells],
                },
            )
        # Nothing is shortened or padded: the author rewrites the clue or the list.
        raise PlacementError(
            f"Could not build the case in a {params.size}x{params.size} grid after "
            f"{params.max_attempts} attempts: the {len(letters)}-letter clue needed free cells "
            f"({too_few_cells} attempts left too few) and the missing word appeared in the grid "
            f"({missing_appeared} attempts)"
        )

    def render(self, puzzle: Puzzle, canvas, box: Rect, solution: bool) -> None:
        params = CaseFileParams(**puzzle.params)
        if params.caption_pt < params.min_font_pt:
            raise ValueError(
                f"Caption would be {params.caption_pt:g} pt, under {params.min_font_pt} pt"
            )
        data = puzzle.data
        if params.framed:
            draw_framed(canvas, puzzle, params, box, solution, _frame_text(data))
            return
        text = (
            SOLUTION_CAPTION.format(word=data["missing_word"], clue=data["clue"])
            if solution
            else PUZZLE_CAPTION.format(count=len(data["clue_cells"]))
        )
        lines = simpleSplit(text, BODY_FONT, params.caption_pt, box.width)
        line_height = params.caption_pt + CAPTION_GAP_PT
        caption_height = len(lines) * line_height + CAPTION_GAP_PT

        # The caption sits above the grid, so the grid is at the top of the inner box in both
        # modes and the clue circles below can use the same geometry as wordsearch.
        inner = Rect(box.x, box.y, box.width, box.height - caption_height)
        canvas.setFont(BODY_FONT, params.caption_pt)
        for index, line in enumerate(lines):
            top = box.y + box.height - params.caption_pt
            canvas.drawString(box.x, top - index * line_height, line)

        WORD_SEARCH.render(
            Puzzle(type_id=WORD_SEARCH.id, seed=puzzle.seed, params=puzzle.params, data=data),
            canvas,
            inner,
            solution,
        )
        if not solution:
            return

        size = len(data["grid"])
        cell = min(inner.width, inner.height) / size
        grid_left = inner.x + (inner.width - cell * size) / 2
        grid_top = inner.y + inner.height
        canvas.saveState()
        canvas.setStrokeGray(0.35)
        canvas.setLineWidth(0.75)
        for row, col in data["clue_cells"]:
            canvas.circle(
                grid_left + (col + 0.5) * cell, grid_top - (row + 0.5) * cell, cell * 0.45
            )
        canvas.restoreState()

    def framed_side(self, puzzle: Puzzle, box: Rect) -> float:
        return framed_side(puzzle, CaseFileParams(**puzzle.params), box, _frame_text(puzzle.data))


CASE_FILE = register(CaseFile())
