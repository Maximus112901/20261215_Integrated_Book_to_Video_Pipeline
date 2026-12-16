"""A canvas that refuses text under a large print book's floor (ADR 0035).

The check runs where text is drawn, so it holds for every page kind and every plugin that draws
with `drawString`, `drawCentredString` or `drawRightString`. Text drawn another way (a text
object or a flowable) is not checked, so new code must use these three calls. It never shrinks
or moves text: a violation stops the build.
"""

from collections.abc import Iterator
from contextlib import contextmanager

from puzzlebook.config import TypeFloor
from puzzlebook.core.line_floor import LineFloorCanvas


class FloorCanvas(LineFloorCanvas):
    def __init__(self, *args, floor: TypeFloor, **kwargs):
        super().__init__(*args, **kwargs)
        self._type_floor = floor
        self._small_text = False

    @contextmanager
    def small_text(self) -> Iterator[None]:
        """For the page number and copyright line, which have their own, lower floor."""
        self._small_text = True
        try:
            yield
        finally:
            self._small_text = False

    def _check_floor(self, text) -> None:
        least = self._type_floor.small_pt if self._small_text else self._type_floor.reading_pt
        # The size test comes first: it runs once per grid cell, and nearly always passes.
        if self._fontsize >= least - 0.001 or not str(text).strip():
            return
        raise ValueError(
            f"Page {self.getPageNumber()} would print {self._fontsize:g} pt text, under the "
            f"large print floor of {least:g} pt: {str(text)[:40]!r}"
        )

    def drawString(self, x, y, text, *args, **kwargs):
        self._check_floor(text)
        return super().drawString(x, y, text, *args, **kwargs)

    def drawCentredString(self, x, y, text, *args, **kwargs):
        self._check_floor(text)
        return super().drawCentredString(x, y, text, *args, **kwargs)

    def drawRightString(self, x, y, text, *args, **kwargs):
        self._check_floor(text)
        return super().drawRightString(x, y, text, *args, **kwargs)
