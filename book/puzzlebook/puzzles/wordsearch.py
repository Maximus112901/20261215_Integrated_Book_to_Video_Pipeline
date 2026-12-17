"""Word search plugin (FR-20, FR-21). Placement is longest-first with seeded retries."""

import math
import string
from random import Random
from typing import Literal

from pydantic import BaseModel

from puzzlebook.puzzles.base import BODY_FONT, ContentSpec, Puzzle, Rect, register
from puzzlebook.puzzles.framed import FrameText, draw_framed, framed_side

DIRECTIONS_BY_DIFFICULTY: dict[str, list[tuple[int, int]]] = {
    "easy": [(0, 1), (1, 0)],
    "medium": [(0, 1), (1, 0), (1, 1)],
    "hard": [(0, 1), (1, 0), (1, 1), (-1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1)],
}

POSITION_TRIES_PER_WORD = 100
LIST_COLUMNS = 3
LETTER_TO_CELL_RATIO = 0.65


class PlacementError(ValueError):
    """The words do not fit the grid; shrink the list or enlarge the grid.

    A ValueError so the CLI and the web page show it like any other rule violation."""


class WordSearchParams(BaseModel):
    size: int = 15
    difficulty: Literal["easy", "medium", "hard"] = "easy"
    # The pipeline fills this from config.toml (kdp.fonts.min_pt); the plugin never reads config.
    min_font_pt: float = 7.0
    # Also from the pipeline (the book's type scale), so large print can raise it (ADR 0035).
    list_font_pt: float = 11.0
    max_attempts: int = 200
    # The large print page (puzzles/framed.py). The pipeline sets all three.
    framed: bool = False
    list_title: str = ""
    grid_pt: float | None = None


def _fits(grid, word, row, col, d_row, d_col) -> bool:
    size = len(grid)
    end_row, end_col = row + d_row * (len(word) - 1), col + d_col * (len(word) - 1)
    if not (0 <= end_row < size and 0 <= end_col < size):
        return False
    for i, letter in enumerate(word):
        cell = grid[row + d_row * i][col + d_col * i]
        if cell not in ("", letter):
            return False
    return True


def _try_place_all(words, size, directions, rng):
    grid = [[""] * size for _ in range(size)]
    placements = []
    for word in words:
        for _ in range(POSITION_TRIES_PER_WORD):
            d_row, d_col = rng.choice(directions)
            row, col = rng.randrange(size), rng.randrange(size)
            if _fits(grid, word, row, col, d_row, d_col):
                for i, letter in enumerate(word):
                    grid[row + d_row * i][col + d_col * i] = letter
                placements.append({"word": word, "row": row, "col": col, "dr": d_row, "dc": d_col})
                break
        else:
            return None
    return grid, placements


def _grid_form(display: str) -> str:
    """ "CANDY CANE" is printed in the list but placed as CANDYCANE."""
    return "".join(display.replace("-", " ").split())


def _validate_words(words: list[str], size: int) -> None:
    if not words:
        raise ValueError("A word search needs at least one word")
    for word in words:
        if not (word.isascii() and word.isalpha() and word.isupper()):
            raise ValueError(f"Word {word!r} must be letters A-Z only")
        if len(word) > size:
            raise ValueError(f"Word {word!r} is longer than the {size}-cell grid")
    if len(set(words)) != len(words):
        raise ValueError("Words must be unique within a puzzle")


class WordSearch:
    id = "wordsearch"
    name = "Word Search"
    content_spec = ContentSpec(kind="words", per_puzzle=15, min_len=4, max_len=12)
    params_model = WordSearchParams
    puzzles_per_page = 1
    # Four per page keeps every solution letter at or above KDP's 7 pt minimum on a 15x15 grid.
    solutions_per_page = 4

    def generate(self, params: WordSearchParams, content: list[str] | None, rng: Random) -> Puzzle:
        displays = {_grid_form(entry): entry for entry in content or []}
        entry_count = len(content or [])
        words = list(displays)
        _validate_words(words, params.size)
        if len(words) != entry_count:
            raise ValueError("Words must be unique within a puzzle")
        # Longest first leaves the most room for the hardest words; the name breaks ties so the
        # order never depends on input order.
        ordered = sorted(words, key=lambda word: (-len(word), word))
        directions = DIRECTIONS_BY_DIFFICULTY[params.difficulty]
        for _ in range(params.max_attempts):
            result = _try_place_all(ordered, params.size, directions, rng)
            if result is not None:
                grid, placements = result
                filled = [
                    "".join(cell or rng.choice(string.ascii_uppercase) for cell in row)
                    for row in grid
                ]
                # The pipeline stamps the real seed; the plugin only sees the RNG.
                return Puzzle(
                    type_id=self.id,
                    seed=0,
                    params=params.model_dump(),
                    data={
                        "grid": filled,
                        "placements": placements,
                        "words": [displays[word] for word in ordered],
                    },
                )
        raise PlacementError(
            f"Could not place {len(words)} words in a {params.size}x{params.size} grid "
            f"after {params.max_attempts} attempts"
        )

    def render(self, puzzle: Puzzle, canvas, box: Rect, solution: bool) -> None:
        params = WordSearchParams(**puzzle.params)
        if params.framed:
            draw_framed(canvas, puzzle, params, box, solution)
            return
        grid = puzzle.data["grid"]
        size = len(grid)
        words = puzzle.data["words"]

        list_height = 0.0
        if not solution:
            list_rows = math.ceil(len(words) / LIST_COLUMNS)
            list_height = list_rows * (params.list_font_pt + 4) + 14
        cell = min(box.width, box.height - list_height) / size
        letter_pt = cell * LETTER_TO_CELL_RATIO
        if letter_pt < params.min_font_pt or params.list_font_pt < params.min_font_pt:
            raise ValueError(
                f"Letters would be {letter_pt:.1f} pt, under the {params.min_font_pt} pt minimum"
            )

        grid_left = box.x + (box.width - cell * size) / 2
        grid_top = box.y + box.height

        def centre(row: int, col: int) -> tuple[float, float]:
            return grid_left + (col + 0.5) * cell, grid_top - (row + 0.5) * cell

        if solution:
            canvas.saveState()
            canvas.setLineCap(1)
            canvas.setStrokeGray(0.78)
            canvas.setLineWidth(cell * 0.75)
            for placement in puzzle.data["placements"]:
                last = len(placement["word"]) - 1
                x0, y0 = centre(placement["row"], placement["col"])
                x1, y1 = centre(
                    placement["row"] + placement["dr"] * last,
                    placement["col"] + placement["dc"] * last,
                )
                canvas.line(x0, y0, x1, y1)
            canvas.restoreState()

        canvas.setFont(BODY_FONT, letter_pt)
        for row_index, row in enumerate(grid):
            for col_index, letter in enumerate(row):
                x, y = centre(row_index, col_index)
                # 0.35 em below centre approximates the middle of a capital letter's height.
                canvas.drawCentredString(x, y - letter_pt * 0.35, letter)

        if not solution:
            canvas.setFont(BODY_FONT, params.list_font_pt)
            column_width = box.width / LIST_COLUMNS
            list_top = grid_top - cell * size - 18
            # Placement order is longest-first, but solvers scan an alphabetical list faster.
            for index, word in enumerate(sorted(words)):
                row, col = divmod(index, LIST_COLUMNS)
                canvas.drawString(
                    box.x + col * column_width, list_top - row * (params.list_font_pt + 4), word
                )

    def framed_side(self, puzzle: Puzzle, box: Rect) -> float:
        return framed_side(puzzle, WordSearchParams(**puzzle.params), box, FrameText())


WORD_SEARCH = register(WordSearch())
