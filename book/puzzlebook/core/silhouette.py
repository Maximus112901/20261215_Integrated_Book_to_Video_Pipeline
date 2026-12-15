"""A flat black figure in a lit doorway, drawn from trait tags (root ADR 0010).

Code only: no image model, no licence entry, no likeness record. The same traits give the same
drawing, so a rebuilt book is the same bytes (NFR-2). A trait with no shape here is not in the
pack's closed list. Only the detail that the prologue shows is drawn, so the picture cannot give
more than the text does.
"""

from collections.abc import Sequence

from puzzlebook.puzzles.base import Rect

DOOR_GRAY = 0.88
FRAME_GRAY = 0.35
HEIGHT_SHARE = {"tall": 0.92, "short": 0.66}
DEFAULT_HEIGHT = 0.80
WIDTH_SHARE = {"broad": 1.3, "slim": 0.8}


def _shapes(traits: Sequence[str]) -> tuple[float, float]:
    height = next((HEIGHT_SHARE[tag] for tag in traits if tag in HEIGHT_SHARE), DEFAULT_HEIGHT)
    width = next((WIDTH_SHARE[tag] for tag in traits if tag in WIDTH_SHARE), 1.0)
    return height, width


def draw_silhouette(canvas, box: Rect, traits: Sequence[str]) -> Rect:
    """Draws the doorway and the figure inside `box`. Returns `box`."""
    canvas.saveState()
    canvas.setFillGray(DOOR_GRAY)
    canvas.setStrokeGray(FRAME_GRAY)
    canvas.setLineWidth(1.5)
    canvas.rect(box.x, box.y, box.width, box.height, fill=1, stroke=1)
    canvas.setFillGray(0)
    canvas.setStrokeGray(0)
    height_share, width_share = _shapes(traits)
    height = box.height * height_share
    unit = height / 10  # the figure is ten units tall
    centre = box.x + box.width / 2
    floor = box.y
    body_half = unit * 1.25 * width_share
    coat = "long_coat" in traits
    # Legs, torso and head. A long coat hides the legs.
    leg_top = floor + unit * (1.0 if coat else 4.2)
    if not coat:
        for offset in (-0.55, 0.55):
            canvas.rect(
                centre + unit * offset - unit * 0.3,
                floor,
                unit * 0.6,
                leg_top - floor,
                fill=1,
                stroke=0,
            )
    torso_bottom = floor + unit * (0.8 if coat else 4.0)
    torso_top = floor + unit * 8.0
    hem = body_half * (1.35 if coat else 1.0)
    path = canvas.beginPath()
    path.moveTo(centre - hem, torso_bottom)
    path.lineTo(centre + hem, torso_bottom)
    path.lineTo(centre + body_half, torso_top)
    path.lineTo(centre - body_half, torso_top)
    path.close()
    canvas.drawPath(path, fill=1, stroke=0)
    head_radius = unit * 1.0
    head_y = torso_top + unit * 0.2 + head_radius
    canvas.circle(centre, head_y, head_radius, fill=1, stroke=0)
    if "hat" in traits:
        brim = head_radius * 1.9
        canvas.rect(
            centre - brim, head_y + head_radius * 0.55, brim * 2, unit * 0.28, fill=1, stroke=0
        )
        canvas.rect(
            centre - head_radius * 0.8,
            head_y + head_radius * 0.6,
            head_radius * 1.6,
            unit * 1.1,
            fill=1,
            stroke=0,
        )
    side = centre + hem + unit * 0.5
    canvas.setLineWidth(unit * 0.28)
    canvas.setLineCap(1)
    if "cane" in traits:
        canvas.line(side, floor, side, floor + unit * 4.6)
        canvas.line(side, floor + unit * 4.6, side - unit * 0.7, floor + unit * 4.6)
    if "umbrella" in traits:
        canvas.line(side, floor, side + unit * 0.4, floor + unit * 6.0)
        canvas.line(side + unit * 0.4, floor + unit * 6.0, side + unit * 0.4, floor + unit * 7.0)
    if "bag" in traits:
        left = centre - hem - unit * 1.4
        canvas.roundRect(
            left, floor + unit * 3.0, unit * 1.5, unit * 1.2, unit * 0.2, fill=1, stroke=0
        )
    if "left_hand" in traits:
        canvas.line(
            centre + body_half,
            torso_top - unit * 0.8,
            centre + body_half + unit * 1.0,
            torso_top + unit * 1.2,
        )
        canvas.circle(
            centre + body_half + unit * 1.0, torso_top + unit * 1.4, unit * 0.35, fill=1, stroke=0
        )
    canvas.restoreState()
    return box
