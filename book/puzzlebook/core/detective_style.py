"""Detective-file decorations for story-book interiors, drawn in code with ReportLab.

Black ink and light grey tints only, no raster and no outside file, so nothing here needs a licence
entry and the same book still gives the same bytes (NFR-2). Every motif stays inside the page's
content area (KDP margins) and raises when it would not, like the story pages' text: a refused
build is better than art cut off at the trim. Only story books use these; plain word search books
are drawn as before.
"""

import math

from reportlab.pdfbase.pdfmetrics import stringWidth

from puzzlebook.core.layout import PageGeometry
from puzzlebook.puzzles.base import BOLD_FONT, Rect

TAB_EXTRA_PT = 8  # the heading tab is its text size plus this; the body starts TAB_GAP_PT below
TAB_GAP_PT = 20
TAB_PAD_PT = 8
TAB_GREY = 0.88
STAMP_PT = 10  # above KDP's 7 pt text minimum
STAMP_PAD_PT = 5
STAMP_TILT_DEGREES = 4
STAMP_BAND_DROP_PT = 15  # at STAMP_PT: content top to stamp centre, so it sits in the heading band
EDGE_TOLERANCE_PT = 0.01


def _top(geometry: PageGeometry) -> float:
    return geometry.content.y + geometry.content.height


def _require_inside(content: Rect, box: Rect, what: str) -> None:
    inside = (
        box.x >= content.x - EDGE_TOLERANCE_PT
        and box.y >= content.y - EDGE_TOLERANCE_PT
        and box.x + box.width <= content.x + content.width + EDGE_TOLERANCE_PT
        and box.y + box.height <= content.y + content.height + EDGE_TOLERANCE_PT
    )
    if not inside:
        raise ValueError(f"The {what} does not fit inside the page's safe area")


def tab_height_pt(size: float) -> float:
    return size + TAB_EXTRA_PT


def draw_tab_heading(
    canvas, geometry: PageGeometry, text: str, *, font: str = BOLD_FONT, size: float = 18
) -> float:
    """A page heading on a grey file-folder tab with a rule across the page.

    Returns the y where the body starts. The tab takes the room the plain heading took, so the
    body keeps its place.
    """
    content = geometry.content
    top = _top(geometry)
    width = stringWidth(text, font, size) + 2 * TAB_PAD_PT
    tab_height = tab_height_pt(size)
    tab = Rect(content.x, top - tab_height, width, tab_height)
    _require_inside(content, tab, "heading tab")
    canvas.saveState()
    canvas.setFillGray(TAB_GREY)
    canvas.setLineWidth(0.75)
    canvas.roundRect(tab.x, tab.y, tab.width, tab.height, 4, stroke=1, fill=1)
    canvas.line(content.x, tab.y, content.x + content.width, tab.y)
    canvas.setFillGray(0)
    canvas.setFont(font, size)
    canvas.drawString(tab.x + TAB_PAD_PT, top - size, text)
    canvas.restoreState()
    return tab.y - TAB_GAP_PT


def draw_stamp(
    canvas,
    content: Rect,
    text: str,
    center_x: float,
    center_y: float,
    tilt: float = STAMP_TILT_DEGREES,
    size: float = STAMP_PT,
) -> Rect:
    """An outlined, slightly tilted rubber-stamp box. Returns its bounding box on the page."""
    width = stringWidth(text, BOLD_FONT, size) + 2 * STAMP_PAD_PT
    height = size + 2 * STAMP_PAD_PT - 2
    angle = math.radians(tilt)
    bound_width = width * math.cos(angle) + height * math.sin(angle)
    bound_height = width * math.sin(angle) + height * math.cos(angle)
    bounds = Rect(
        center_x - bound_width / 2, center_y - bound_height / 2, bound_width, bound_height
    )
    _require_inside(content, bounds, f"{text!r} stamp")
    canvas.saveState()
    canvas.translate(center_x, center_y)
    canvas.rotate(tilt)
    canvas.setLineWidth(1.4)
    canvas.rect(-width / 2, -height / 2, width, height)
    canvas.setLineWidth(0.75)
    canvas.rect(-width / 2 + 2, -height / 2 + 2, width - 4, height - 4)
    canvas.setFont(BOLD_FONT, size)
    canvas.drawCentredString(0, -size * 0.35, text)
    canvas.restoreState()
    return bounds


def draw_band_stamp(canvas, geometry: PageGeometry, text: str) -> Rect:
    """The stamp at the right end of the heading band, level with the tab."""
    content = geometry.content
    size = geometry.scale.stamp_pt
    width = stringWidth(text, BOLD_FONT, size) + 2 * STAMP_PAD_PT
    center_x = content.x + content.width - width / 2 - 4
    # The drop grows with the stamp, so a larger one still sits level with the tab.
    drop = STAMP_BAND_DROP_PT * size / STAMP_PT
    return draw_stamp(canvas, content, text, center_x, _top(geometry) - drop, size=size)


def draw_magnifier(canvas, content: Rect, left: float, bottom: float, size: float) -> Rect:
    """A magnifying glass in a `size` square whose lower left corner is (left, bottom)."""
    box = Rect(left, bottom, size, size)
    _require_inside(content, box, "magnifier")
    radius = size * 0.3
    lens_x, lens_y = left + size * 0.38, bottom + size * 0.62
    reach = radius * math.cos(math.radians(45))
    canvas.saveState()
    canvas.setLineCap(1)
    canvas.setLineWidth(size * 0.09)
    canvas.line(lens_x + reach, lens_y - reach, left + size * 0.92, bottom + size * 0.08)
    canvas.setFillGray(TAB_GREY)
    canvas.setLineWidth(size * 0.04)
    canvas.circle(lens_x, lens_y, radius, stroke=1, fill=1)
    canvas.setLineWidth(max(size * 0.015, 0.75))
    canvas.arc(
        lens_x - radius * 0.62,
        lens_y - radius * 0.62,
        lens_x + radius * 0.62,
        lens_y + radius * 0.62,
        95,
        70,
    )
    canvas.restoreState()
    return box


def draw_fingerprint(canvas, content: Rect, left: float, bottom: float, size: float) -> Rect:
    """Concentric broken arcs that read as a fingerprint, in a `size` square."""
    box = Rect(left, bottom, size, size)
    _require_inside(content, box, "fingerprint")
    center_x, center_y = left + size / 2, bottom + size / 2
    rings = 7
    canvas.saveState()
    canvas.setLineCap(1)
    canvas.setLineWidth(max(size * 0.022, 0.75))
    for ring in range(1, rings + 1):
        radius = size / 2 * ring / rings
        # A fixed gap per ring, rotated ring by ring, breaks the circles like ridges.
        start = (ring * 47) % 360
        gap = 24 + 6 * (ring % 3)
        canvas.arc(
            center_x - radius,
            center_y - radius,
            center_x + radius,
            center_y + radius,
            start + gap,
            360 - 2 * gap,
        )
    canvas.restoreState()
    return box


def centred_left(geometry: PageGeometry, size: float) -> float:
    return geometry.center_x - size / 2
