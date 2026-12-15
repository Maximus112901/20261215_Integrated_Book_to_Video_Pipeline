"""Finds how far down a page's text really reaches, so props can use the room below it.

A puzzle plugin fits its grid and word list into the box it is given and does not say how much of
the box it used. Drawing it once on a scratch canvas that notes the lowest text answers that
without touching the plugin. The plugins draw text only with drawString and drawCentredString.
"""

import math
from collections.abc import Callable
from io import BytesIO

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.puzzles.base import BODY_FONT

DESCENT_SHARE = 0.3  # of the font size, below the baseline, for letters like g and y
FLOOR_MARGIN_PT = 6


class _TextFloor(Canvas):
    def __init__(self, *args, **kwargs) -> None:
        super().__init__(*args, **kwargs)
        self.lowest = math.inf

    def _note(self, baseline: float) -> None:
        self.lowest = min(self.lowest, baseline - DESCENT_SHARE * self._fontsize)

    def drawString(self, x, y, text, *args, **kwargs) -> None:
        self._note(y)
        super().drawString(x, y, text, *args, **kwargs)

    def drawCentredString(self, x, y, text, *args, **kwargs) -> None:
        self._note(y)
        super().drawCentredString(x, y, text, *args, **kwargs)

    def drawRightString(self, x, y, text, *args, **kwargs) -> None:
        self._note(y)
        super().drawRightString(x, y, text, *args, **kwargs)


def text_floor(
    draw: Callable[[Canvas], None], width: float, height: float, fallback: float
) -> float:
    """The y the lowest text reaches (plus a margin), or `fallback` when `draw` draws no text."""
    scratch = _TextFloor(
        BytesIO(), pagesize=(width, height), invariant=1, initialFontName=BODY_FONT
    )
    draw(scratch)
    if scratch.lowest == math.inf:
        return fallback
    return max(fallback, scratch.lowest - FLOOR_MARGIN_PT)
