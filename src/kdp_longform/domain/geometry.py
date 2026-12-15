"""Grid cell to stage pixel mapping. Pure math, no drawing."""

from dataclasses import dataclass

from kdp_longform.domain.book import Placement
from kdp_longform.domain.settings import Rect


@dataclass(frozen=True)
class GridGeometry:
    """A square grid of `size` cells drawn inside `board` (stage pixels)."""

    board: Rect
    size: int

    @property
    def cell(self) -> float:
        return self.board.w / self.size

    def cell_rect(self, row: int, col: int) -> Rect:
        if not (0 <= row < self.size and 0 <= col < self.size):
            raise ValueError(f"cell ({row}, {col}) is outside a {self.size}x{self.size} grid")
        return Rect(
            self.board.x + col * self.cell, self.board.y + row * self.cell, self.cell, self.cell
        )

    def cell_center(self, row: int, col: int) -> tuple[float, float]:
        rect = self.cell_rect(row, col)
        return rect.x + rect.w / 2, rect.y + rect.h / 2

    def word_path(self, placement: Placement) -> list[tuple[float, float]]:
        """Cell centres from the first letter to the last."""
        return [self.cell_center(row, col) for row, col in placement.cells()]

    def word_bbox(self, placement: Placement) -> Rect:
        rects = [self.cell_rect(row, col) for row, col in placement.cells()]
        left = min(rect.x for rect in rects)
        top = min(rect.y for rect in rects)
        right = max(rect.right for rect in rects)
        bottom = max(rect.bottom for rect in rects)
        return Rect(left, top, right - left, bottom - top)
