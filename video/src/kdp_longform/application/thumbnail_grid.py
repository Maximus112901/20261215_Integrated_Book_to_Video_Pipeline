"""Which small part of a printed grid the thumbnail shows, and which cells it circles.

The letters come from the book's own grid. The circle covers exactly the cells of the word's
placement, and those cells must spell the word (domain rule: reveals are exact).
"""

from dataclasses import dataclass

from kdp_longform.domain.book import Grid, Placement
from kdp_longform.domain.errors import PlanError


@dataclass(frozen=True)
class GridCrop:
    row: int  # top-left cell of the window in the full grid
    col: int
    letters: tuple[str, ...]  # one string per window row
    circled: tuple[tuple[int, int], ...]  # (row, col) inside the window, in word order


def find_placement(grid: Grid, word: str) -> Placement:
    """The placement of a word in the grid. A word that is not in the grid is an error."""
    wanted = word.upper()
    for placement in grid.placements:
        if wanted in (placement.word.upper(), placement.display.upper()):
            return placement
    raise PlanError(f"{word} is not a placed word of grid {grid.grid_id}")


def crop_around(grid: Grid, placement: Placement, max_cols: int, max_rows: int) -> GridCrop:
    """The window of at most `max_cols` x `max_rows` letters that holds the whole word, with the
    word in its middle where the grid edge allows."""
    spelled = grid.spelled_by(placement)
    if spelled != placement.word.upper():
        raise PlanError(f"the cells of {placement.word} spell {spelled}: the grid is wrong")
    wide, high = min(max_cols, grid.size), min(max_rows, grid.size)
    rows = [row for row, _ in placement.cells()]
    cols = [col for _, col in placement.cells()]
    if max(rows) - min(rows) + 1 > high or max(cols) - min(cols) + 1 > wide:
        raise PlanError(f"{placement.word} does not fit in a {wide} x {high} window")
    row0 = _start(min(rows), max(rows), high, grid.size)
    col0 = _start(min(cols), max(cols), wide, grid.size)
    letters = tuple(grid.rows[row0 + i][col0 : col0 + wide] for i in range(high))
    circled = tuple((row - row0, col - col0) for row, col in placement.cells())
    return GridCrop(row0, col0, letters, circled)


def _start(low: int, high: int, window: int, size: int) -> int:
    centred = low - (window - (high - low + 1)) // 2
    return min(max(0, centred), size - window)


def letters_only(word: str) -> str:
    return "".join(letter for letter in word.casefold() if letter.isalnum())


def words_shown(rounds: list[dict], grid_id: str) -> set[str]:
    """The words that the video reveals on one grid, from `rounds.json`: the spotlight words and
    the sweep at the end of the round. Each is reduced to its letters."""
    shown: set[str] = set()
    for entry in rounds:
        if entry.get("type") == "puzzle" and entry.get("grid_id") == grid_id:
            shown |= {letters_only(item["target"]) for item in entry.get("spotlights", [])}
            shown |= {letters_only(word) for word in entry.get("sweep", [])}
    return shown
