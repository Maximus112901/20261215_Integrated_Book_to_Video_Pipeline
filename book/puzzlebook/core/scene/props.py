"""Case-file props drawn in code in greys: envelope, paper clip, tape, polaroid and the like.

No raster and no outside file, so nothing here needs a licence entry and the same book still gives
the same bytes (NFR-2). Every `draw` paints inside a width x height box centred on the origin; the
arranger moves and tilts the box, so a prop never has to know where it lands.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass
from random import Random
from typing import Literal

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.core.detective_style import draw_fingerprint, draw_magnifier
from puzzlebook.core.scene.palette import (
    GLASS,
    INK,
    KRAFT,
    KRAFT_EDGE,
    KRAFT_FLAP,
    METAL,
    PAPER,
    PEN,
    SHADOW,
    TAPE,
    WOOD_SEAM,
)
from puzzlebook.puzzles.base import Rect

DrawFunction = Callable[[Canvas, float, float], None]

# The detective helpers check a safe area; a prop is placed by the arranger, so give them room.
_UNBOUNDED = Rect(-10_000, -10_000, 20_000, 20_000)


@dataclass(frozen=True)
class Prop:
    name: str
    draw: DrawFunction
    aspect: float  # width / height
    sizes: tuple[float, float]  # width in points on a crowded page, and at most on a roomy one
    # "base" props start a pile (an envelope, a photo); "topper" props are laid over a base (a
    # magnifier, a clip); "spot" props stand alone.
    role: Literal["base", "topper", "spot"] = "spot"


def stroke_style(canvas: Canvas, gray: float = INK, line: float = 1.0) -> None:
    canvas.setStrokeGray(gray)
    canvas.setLineWidth(max(line, 0.75))  # thinner lines may not print
    canvas.setLineCap(1)
    canvas.setLineJoin(1)


def _drop_shadow(canvas: Canvas, left: float, bottom: float, width: float, height: float) -> None:
    canvas.setFillGray(SHADOW)
    canvas.rect(left + 2.5, bottom - 2.5, width, height, stroke=0, fill=1)


def draw_envelope(canvas: Canvas, width: float, height: float) -> None:
    """A brown kraft envelope, flap down, with a string-and-button tie."""
    left, bottom = -width / 2, -height / 2
    flap_tip = (0, height * 0.02)
    _drop_shadow(canvas, left, bottom, width, height)
    canvas.setFillGray(KRAFT)
    stroke_style(canvas, KRAFT_EDGE, 1)
    canvas.rect(left, bottom, width, height, stroke=1, fill=1)
    stroke_style(canvas, KRAFT_EDGE, 0.6)
    canvas.line(left, bottom, *flap_tip)
    canvas.line(-left, bottom, *flap_tip)
    flap = canvas.beginPath()
    flap.moveTo(left, -bottom)
    flap.lineTo(*flap_tip)
    flap.lineTo(-left, -bottom)
    canvas.setFillGray(KRAFT_FLAP)
    stroke_style(canvas, KRAFT_EDGE, 1)
    canvas.drawPath(flap, stroke=1, fill=1)
    canvas.setFillGray(PAPER)
    canvas.circle(flap_tip[0], flap_tip[1] + height * 0.02, width * 0.045, stroke=1, fill=1)
    stroke_style(canvas, KRAFT_EDGE, 0.8)  # the string winds down from the button
    canvas.bezier(
        0, flap_tip[1] - height * 0.03, width * 0.12, -height * 0.2, -width * 0.1, -height * 0.3,
        0, -height * 0.4,
    )  # fmt: skip


def draw_paper_clip(canvas: Canvas, width: float, height: float) -> None:
    stroke_style(canvas, METAL, max(1.0, width * 0.16))
    canvas.roundRect(-width / 2, -height / 2, width, height * 0.82, width / 2, stroke=1, fill=0)
    canvas.roundRect(
        -width * 0.2, -height * 0.32, width * 0.4, height * 0.62, width * 0.2, stroke=1, fill=0
    )


def draw_tape(canvas: Canvas, width: float, height: float) -> None:
    """A strip of masking tape with torn zigzag ends."""
    teeth = 4
    outline = canvas.beginPath()
    outline.moveTo(-width / 2, height / 2)
    outline.lineTo(width / 2, height / 2)
    for tooth in range(teeth):
        outline.lineTo(
            width / 2 - (height * 0.15 if tooth % 2 == 0 else 0),
            height / 2 - (tooth + 1) * height / teeth,
        )
    outline.lineTo(-width / 2, -height / 2)
    for tooth in range(teeth):
        outline.lineTo(
            -width / 2 + (height * 0.15 if tooth % 2 == 0 else 0),
            -height / 2 + (tooth + 1) * height / teeth,
        )
    outline.close()  # fmt: skip
    canvas.setFillGray(TAPE)
    stroke_style(canvas, WOOD_SEAM, 0.5)
    canvas.drawPath(outline, stroke=1, fill=1)


def draw_coffee_ring(canvas: Canvas, width: float, height: float) -> None:
    """A mug stain: two broken rings that let the table show through."""
    radius = min(width, height) * 0.45
    stroke_style(canvas, WOOD_SEAM, max(1.5, radius * 0.1))
    canvas.arc(-radius, -radius, radius, radius, 15, 290)
    stroke_style(canvas, WOOD_SEAM, 0.7)
    inner = radius * 0.9
    canvas.arc(-inner, -inner, inner, inner, 110, 230)


def draw_polaroid(canvas: Canvas, width: float, height: float) -> None:
    """An instant photo of a silhouette: a suspect nobody can name."""
    left, bottom = -width / 2, -height / 2
    _drop_shadow(canvas, left, bottom, width, height)
    canvas.setFillGray(PAPER)
    stroke_style(canvas, KRAFT_EDGE, 0.6)
    canvas.rect(left, bottom, width, height, stroke=1, fill=1)
    margin = width * 0.09
    photo = Rect(left + margin, bottom + height * 0.24, width - 2 * margin, height * 0.68)
    canvas.setFillGray(GLASS - 0.2)
    canvas.rect(photo.x, photo.y, photo.width, photo.height, stroke=0, fill=1)
    canvas.saveState()
    clip = canvas.beginPath()
    clip.rect(photo.x, photo.y, photo.width, photo.height)
    canvas.clipPath(clip, stroke=0, fill=0)
    canvas.setFillGray(PEN + 0.1)
    centre = photo.x + photo.width / 2
    canvas.circle(centre, photo.y + photo.height * 0.62, photo.width * 0.17, stroke=0, fill=1)
    canvas.ellipse(
        centre - photo.width * 0.34,
        photo.y - photo.height * 0.3,
        centre + photo.width * 0.34,
        photo.y + photo.height * 0.36,
        stroke=0,
        fill=1,
    )
    canvas.restoreState()
    stroke_style(canvas, KRAFT_EDGE, 0.6)
    canvas.rect(photo.x, photo.y, photo.width, photo.height, stroke=1, fill=0)


def draw_pushpin(canvas: Canvas, width: float, height: float) -> None:
    radius = min(width, height) * 0.32
    canvas.setFillGray(SHADOW)
    canvas.circle(radius * 0.35, -radius * 0.35, radius, stroke=0, fill=1)
    canvas.setFillGray(PEN)
    stroke_style(canvas, INK, 0.8)
    canvas.circle(0, 0, radius, stroke=1, fill=1)
    canvas.setFillGray(GLASS)
    canvas.circle(-radius * 0.35, radius * 0.35, radius * 0.25, stroke=0, fill=1)


def draw_magnifier_prop(canvas: Canvas, width: float, height: float) -> None:
    size = min(width, height)
    draw_magnifier(canvas, _UNBOUNDED, -size / 2, -size / 2, size)


def draw_fingerprint_prop(canvas: Canvas, width: float, height: float) -> None:
    size = min(width, height)
    draw_fingerprint(canvas, _UNBOUNDED, -size / 2, -size / 2, size)


def draw_red_underline(
    canvas: Canvas, left: float, right: float, baseline: float, rng: Random
) -> None:
    """Two hand-drawn pen strokes under a phrase, ending in a flick; dark grey stands in for red."""
    canvas.saveState()
    strokes = (
        (0.0, 1.9, left - 2, right + 4),
        (-2.4, 1.2, left + (right - left) * 0.12, right - 6),
    )
    for offset, line, start, end in strokes:
        stroke_style(canvas, PEN, line)
        path = canvas.beginPath()
        path.moveTo(start, baseline + offset + rng.uniform(-0.8, 0.8))
        steps = max(2, int((end - start) // 14))
        for step in range(1, steps + 1):
            position = start + (end - start) * step / steps
            path.lineTo(position, baseline + offset + rng.uniform(-1.0, 1.0) - step * 0.05)
        path.lineTo(end + 3, baseline + offset + 2.5)  # the flick at the end of the stroke
        canvas.drawPath(path, stroke=1, fill=0)
    canvas.restoreState()


def wave_points(width: float, amplitude: float, waves: float, steps: int = 24):
    """Points of one sine wave from -width/2 to width/2, for the cruise props."""
    return [
        (-width / 2 + width * step / steps, amplitude * math.sin(math.tau * waves * step / steps))
        for step in range(steps + 1)
    ]


GENERIC_PROPS: tuple[Prop, ...] = (
    Prop("envelope", draw_envelope, 1.45, (34, 140), "base"),
    Prop("paper clip", draw_paper_clip, 0.38, (11, 18), "topper"),
    Prop("coffee ring", draw_coffee_ring, 1.0, (30, 66), "topper"),
    Prop("polaroid", draw_polaroid, 0.85, (28, 96), "base"),
    Prop("pushpin", draw_pushpin, 1.0, (16, 26), "topper"),
    Prop("magnifier", draw_magnifier_prop, 1.0, (30, 84), "topper"),
    Prop("fingerprint", draw_fingerprint_prop, 1.0, (28, 60)),
)
