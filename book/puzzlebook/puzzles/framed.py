"""The large print word search page: a framed square grid with a headed word list of the same width.

Both word search plugins draw with this when `params.framed` is set, which the pipeline does for a
large print book only, so other books keep their bytes (NFR-2). The grid is as large as the box
allows. The pipeline passes `grid_pt`, the smallest `framed_side` of the pages that must match.
"""

from dataclasses import dataclass

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, Puzzle, Rect

LETTER_RATIO = 0.68  # of a cell; solutions use it for the bold letters too
LIST_COLUMNS = 4  # fewer when the longest words do not fit side by side
LEADING = 1.2
BAR_PAD_PT = 7
LIST_PAD_PT = 8
GAP_PT = 8
FOOT_PT = 6  # keeps the frame clear of the page number
COLUMN_GAP_PT = 4
CARD_PAD_PT = 12
TINT = 0.86  # title bars; KDP asks for 10% grey or more


@dataclass(frozen=True)
class FrameText:
    """What one plugin prints around the grid. Empty strings print nothing."""

    caption: str = ""  # the title bar above the puzzle grid
    answer: str = ""  # the card at the top of the solution page
    legend: str = "Found words are shaded."  # the title bar above the solution grid


def _lines(text: str, font: str, size: float, width: float) -> list[str]:
    return simpleSplit(text, font, size, width) if text else []


def _bar_height(text: str, size: float, width: float) -> float:
    count = len(_lines(text, BOLD_FONT, size, width - 2 * BAR_PAD_PT))
    return count * size * LEADING + BAR_PAD_PT if count else 0.0


def _columns(words: list[str], size: float, width: float) -> tuple[list[list[str]], list[float]]:
    """Alphabetical words read down each column, and the width each column needs."""
    ordered = sorted(words)
    for count in range(LIST_COLUMNS, 0, -1):
        rows = -(-len(ordered) // count)
        columns = [ordered[start : start + rows] for start in range(0, len(ordered), rows)]
        needed = [max(stringWidth(word, BODY_FONT, size) for word in column) for column in columns]
        if sum(needed) + COLUMN_GAP_PT * 2 * len(columns) <= width:
            break
    return columns, needed


def _list_title(params) -> str:
    return f"Word List: {params.list_title}" if params.list_title else "Word List"


def _list_height(columns: list[list[str]], size: float) -> float:
    return len(columns[0]) * size * LEADING + LIST_PAD_PT


def _require_readable(side: float, cells: int, min_pt: float) -> None:
    letter = side / cells * LETTER_RATIO
    if letter < min_pt:
        raise ValueError(f"Letters would be {letter:.1f} pt, under the {min_pt:g} pt minimum")


def framed_side(puzzle: Puzzle, params, box: Rect, text: FrameText) -> float:
    """The largest grid side that leaves room in `box` for the title bars and the word list."""
    cells = len(puzzle.data["grid"])
    title = _list_title(params)
    side = box.width
    # Narrowing the grid can wrap a title or drop a list column, so measure until it settles.
    for _ in range(6):
        _require_readable(side, cells, params.min_font_pt)
        columns, _ = _columns(puzzle.data["words"], params.list_font_pt, side)
        list_height = _list_height(columns, params.list_font_pt)
        above = _bar_height(text.caption, params.list_font_pt, side)
        below = GAP_PT + _bar_height(title, params.list_font_pt, side) + list_height + FOOT_PT
        fitted = min(side, box.height - above - below)
        if fitted >= side - 0.01:
            break
        side = fitted
    _require_readable(side, cells, params.min_font_pt)
    return side


def _bar(canvas, text: str, left: float, top: float, width: float, size: float) -> float:
    """A tinted title bar. Returns the y under it."""
    height = _bar_height(text, size, width)
    if not height:
        return top
    canvas.saveState()
    canvas.setFillGray(TINT)
    canvas.setLineWidth(1.5)
    canvas.rect(left, top - height, width, height, stroke=1, fill=1)
    canvas.restoreState()
    canvas.setFont(BOLD_FONT, size)
    y = top - BAR_PAD_PT / 2 - size * 0.9
    for line in _lines(text, BOLD_FONT, size, width - 2 * BAR_PAD_PT):
        canvas.drawCentredString(left + width / 2, y, line)
        y -= size * LEADING
    return top - height


def _grid(canvas, data: dict, left: float, top: float, side: float, solution: bool) -> None:
    cell = side / len(data["grid"])

    def centre(row: int, col: int) -> tuple[float, float]:
        return left + (col + 0.5) * cell, top - (row + 0.5) * cell

    canvas.saveState()
    if solution:
        canvas.setLineCap(1)
        canvas.setStrokeGray(0.78)
        canvas.setLineWidth(cell * 0.72)
        for placement in data["placements"]:
            last = len(placement["word"]) - 1
            end = (
                placement["row"] + placement["dr"] * last,
                placement["col"] + placement["dc"] * last,
            )
            canvas.line(*centre(placement["row"], placement["col"]), *centre(*end))
    canvas.restoreState()

    letter_pt = cell * LETTER_RATIO
    canvas.setFont(BOLD_FONT if solution else BODY_FONT, letter_pt)
    for row_index, row in enumerate(data["grid"]):
        for col_index, letter in enumerate(row):
            x, y = centre(row_index, col_index)
            canvas.drawCentredString(x, y - letter_pt * 0.35, letter)

    canvas.saveState()
    canvas.setLineWidth(3)
    canvas.rect(left, top - side, side, side)
    if solution:
        canvas.setLineWidth(1)
        canvas.setStrokeGray(0.2)
        for row, col in data.get("clue_cells", ()):
            canvas.circle(*centre(row, col), cell * 0.45)
    canvas.restoreState()


def _word_list(canvas, words, left: float, top: float, width: float, size: float) -> None:
    columns, needed = _columns(words, size, width)
    height = _list_height(columns, size)
    spare = (width - sum(needed)) / len(columns)
    canvas.saveState()
    canvas.setLineWidth(1.5)
    canvas.rect(left, top - height, width, height)
    canvas.setFont(BODY_FONT, size)
    x = left
    for index, (column, room) in enumerate(zip(columns, needed, strict=True)):
        for row, word in enumerate(column):
            canvas.drawString(
                x + spare / 2, top - LIST_PAD_PT / 2 - size - row * size * LEADING, word
            )
        x += room + spare
        if index < len(columns) - 1:
            canvas.setLineWidth(0.75)
            canvas.line(x, top - LIST_PAD_PT / 2, x, top - height + LIST_PAD_PT / 2)
    canvas.restoreState()


def _answer_card(canvas, text: str, box: Rect, size: float) -> float:
    """The solution's missing word and clue, on a card across the box. Returns the y under it."""
    top = box.y + box.height
    lines = _lines(text, BODY_FONT, size, box.width - 2 * CARD_PAD_PT)
    if not lines:
        return top
    height = len(lines) * size * LEADING + CARD_PAD_PT
    canvas.saveState()
    canvas.setFillGray(0.88)
    canvas.roundRect(box.x, top - height, box.width, height, 8, stroke=1, fill=1)
    canvas.restoreState()
    canvas.setFont(BODY_FONT, size)
    y = top - CARD_PAD_PT / 2 - size * 0.9
    for line in lines:
        canvas.drawCentredString(box.x + box.width / 2, y, line)
        y -= size * LEADING
    return top - height - GAP_PT


def draw_framed(
    canvas, puzzle: Puzzle, params, box: Rect, solution: bool, text: FrameText = FrameText()
) -> None:
    size = params.list_font_pt
    if solution:
        top = _answer_card(canvas, text.answer, box, size)
        side = box.width
        for _ in range(2):  # the legend may wrap once the grid narrows
            side = min(box.width, top - box.y - _bar_height(text.legend, size, side) - FOOT_PT)
        _require_readable(side, len(puzzle.data["grid"]), params.min_font_pt)
        left = box.x + (box.width - side) / 2
        top = _bar(canvas, text.legend, left, top, side, size)
        _grid(canvas, puzzle.data, left, top, side, True)
        return

    side = params.grid_pt or framed_side(puzzle, params, box, text)
    left = box.x + (box.width - side) / 2
    top = _bar(canvas, text.caption, left, box.y + box.height, side, size)
    _grid(canvas, puzzle.data, left, top, side, False)
    top = _bar(canvas, _list_title(params), left, top - side - GAP_PT, side, size)
    _word_list(canvas, puzzle.data["words"], left, top, side, size)
