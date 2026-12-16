"""The wooden table and the white sheet of paper lying on it, behind a story book's page.

The table fills the whole page including the bleed, so nothing shows white at the trim. The sheet
is pure white and covers the content area, the page number and a small pad, so every grid, list
and line of text keeps the contrast it has in a plain book.
"""

import math
from random import Random

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.core.layout import PageGeometry
from puzzlebook.core.scene.palette import PAPER, SHADOW, WOOD, WOOD_GRAIN, WOOD_SEAM
from puzzlebook.puzzles.base import Rect

SHEET_PAD_PT = 8
SHEET_SHADOW_PT = 3
PLANK_PT = 86
GRAIN_LINES_PER_PLANK = 7
GRAIN_STEP_PT = 22  # distance between the points of one wavy grain line
KNOTS_PER_PAGE = 2


def sheet_rect(geometry: PageGeometry) -> Rect:
    """The paper: content area plus a pad, reaching down far enough to hold the page number."""
    content = geometry.content
    bottom = min(content.y - SHEET_PAD_PT, geometry.number_baseline_y - 9)
    top = content.y + content.height + SHEET_PAD_PT
    return Rect(content.x - SHEET_PAD_PT, bottom, content.width + 2 * SHEET_PAD_PT, top - bottom)


def _grain_line(canvas: Canvas, left: float, width: float, height: float, rng: Random) -> None:
    centre = left + rng.uniform(0.12, 0.88) * width
    amplitude = rng.uniform(0.8, 3.0)  # small enough to stay inside its plank
    wavelength = rng.uniform(140, 320)
    phase = rng.uniform(0, math.tau)
    path = canvas.beginPath()
    y = -GRAIN_STEP_PT
    path.moveTo(centre + amplitude * math.sin(phase), y)
    while y < height + GRAIN_STEP_PT:
        y += GRAIN_STEP_PT
        path.lineTo(centre + amplitude * math.sin(phase + y * math.tau / wavelength), y)
    canvas.drawPath(path, stroke=1, fill=0)


def _knot(canvas: Canvas, centre_x: float, centre_y: float, rng: Random) -> None:
    radius_x = rng.uniform(5, 9)
    for ring in range(1, 4):
        scale = ring / 3
        canvas.ellipse(
            centre_x - radius_x * scale,
            centre_y - radius_x * scale * 1.7,
            centre_x + radius_x * scale,
            centre_y + radius_x * scale * 1.7,
            stroke=1,
            fill=0,
        )


def draw_table(canvas: Canvas, width: float, height: float, rng: Random) -> None:
    """Vertical planks with seams, wavy grain and a couple of knots, edge to edge."""
    canvas.saveState()
    canvas.setFillGray(WOOD)
    canvas.rect(0, 0, width, height, stroke=0, fill=1)
    left = -rng.uniform(0, PLANK_PT)
    planks = []
    while left < width:
        plank_width = PLANK_PT * rng.uniform(0.85, 1.15)
        planks.append((left, plank_width))
        left += plank_width
    canvas.setStrokeGray(WOOD_GRAIN)
    canvas.setLineWidth(0.75)
    for plank_left, plank_width in planks:
        for _ in range(GRAIN_LINES_PER_PLANK):
            _grain_line(canvas, plank_left, plank_width, height, rng)
    for _ in range(KNOTS_PER_PAGE):
        _knot(canvas, rng.uniform(0, width), rng.uniform(0, height), rng)
    canvas.setStrokeGray(WOOD_SEAM)
    canvas.setLineWidth(1)
    for plank_left, plank_width in planks:
        canvas.line(plank_left + plank_width, 0, plank_left + plank_width, height)
    canvas.restoreState()


def draw_sheet(canvas: Canvas, geometry: PageGeometry) -> Rect:
    """The white sheet with a hard offset shadow. Returns the paper's rectangle."""
    sheet = sheet_rect(geometry)
    canvas.saveState()
    canvas.setFillGray(SHADOW)
    canvas.rect(
        sheet.x + SHEET_SHADOW_PT,
        sheet.y - SHEET_SHADOW_PT,
        sheet.width,
        sheet.height,
        stroke=0,
        fill=1,
    )
    canvas.setFillGray(PAPER)
    canvas.setStrokeGray(WOOD_SEAM)
    canvas.setLineWidth(0.75)
    canvas.rect(sheet.x, sheet.y, sheet.width, sheet.height, stroke=1, fill=1)
    canvas.restoreState()
    return sheet
