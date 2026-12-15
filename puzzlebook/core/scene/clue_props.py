"""Props for the place and item tags of a story pack's [narrative] section (ADR 0021, item 9).

A puzzle page shows the props for the tags its clue names. The tag list is the pack's; this map is
the art, so a tag with no entry here is skipped rather than refused (a pack may outgrow the art).
Drawn in code in greys like `cruise.py`: no outside file, so no licence entry.
"""

import math

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.core.scene.cruise import CRUISE_PROPS
from puzzlebook.core.scene.palette import BRASS, GLASS, INK, KRAFT, METAL, PAPER, PEN, SHADOW
from puzzlebook.core.scene.props import Prop, stroke_style


def draw_pot(canvas: Canvas, width: float, height: float) -> None:
    left, bottom = -width / 2, -height / 2
    body_height = height * 0.6
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(METAL)
    canvas.roundRect(
        left + width * 0.1, bottom, width * 0.8, body_height, width * 0.05, stroke=1, fill=1
    )
    canvas.setFillGray(PEN)  # the two handles
    canvas.rect(left, bottom + body_height * 0.6, width * 0.1, height * 0.07, stroke=1, fill=1)
    canvas.rect(
        -left - width * 0.1,
        bottom + body_height * 0.6,
        width * 0.1,
        height * 0.07,
        stroke=1,
        fill=1,
    )
    canvas.setFillGray(GLASS)  # the lid, with a knob
    canvas.rect(
        left + width * 0.06, bottom + body_height, width * 0.88, height * 0.1, stroke=1, fill=1
    )
    canvas.circle(0, bottom + body_height + height * 0.19, height * 0.07, stroke=1, fill=1)


def draw_book_stack(canvas: Canvas, width: float, height: float) -> None:
    left, bottom = -width / 2, -height / 2
    thickness = height / 3
    for level, (inset, shade) in enumerate(((0.0, PEN), (0.08, KRAFT), (0.04, METAL))):
        base = bottom + level * thickness
        stroke_style(canvas, INK, 0.9)
        canvas.setFillGray(shade)
        canvas.rect(left + width * inset, base, width * (1 - inset), thickness, stroke=1, fill=1)
        stroke_style(canvas, PAPER, 0.8)  # a band on the spine
        spine = left + width * (inset + 0.15)
        canvas.line(spine, base + thickness * 0.2, spine, base + thickness * 0.8)


def draw_music_note(canvas: Canvas, width: float, height: float) -> None:
    head = height * 0.13
    stroke_style(canvas, PEN, height * 0.05)
    canvas.setFillGray(PEN)
    for centre_x in (-width * 0.3, width * 0.3):
        canvas.ellipse(
            centre_x - head * 1.2,
            -height * 0.4,
            centre_x + head * 1.2,
            -height * 0.4 + head * 1.8,
            stroke=0,
            fill=1,
        )
        canvas.line(
            centre_x + head * 1.1, -height * 0.4 + head, centre_x + head * 1.1, height * 0.4
        )
    stroke_style(canvas, PEN, height * 0.12)
    canvas.line(-width * 0.3 + head * 1.1, height * 0.38, width * 0.3 + head * 1.1, height * 0.32)


def draw_fanned_cards(canvas: Canvas, width: float, height: float) -> None:
    card_width, card_height = width * 0.5, height * 0.8
    for tilt in (-24, 0, 24):
        canvas.saveState()
        canvas.translate(0, -height * 0.45)
        canvas.rotate(tilt)
        canvas.setFillGray(PAPER)
        stroke_style(canvas, INK, 0.9)
        canvas.roundRect(-card_width / 2, 0, card_width, card_height, 3, stroke=1, fill=1)
        canvas.setFillGray(PEN)  # a spade-like pip
        canvas.circle(0, card_height * 0.55, card_width * 0.14, stroke=0, fill=1)
        canvas.restoreState()


def draw_cabin_door(canvas: Canvas, width: float, height: float) -> None:
    left, bottom = -width / 2, -height / 2
    canvas.setFillGray(SHADOW)
    canvas.rect(left + 2, bottom - 2, width, height, stroke=0, fill=1)
    canvas.setFillGray(KRAFT)
    stroke_style(canvas, INK, 1)
    canvas.rect(left, bottom, width, height, stroke=1, fill=1)
    canvas.setFillGray(BRASS)
    canvas.rect(
        -width * 0.2, height * 0.22, width * 0.4, height * 0.13, stroke=1, fill=1
    )  # number plate
    canvas.circle(width * 0.28, -height * 0.05, width * 0.06, stroke=1, fill=1)  # handle
    stroke_style(canvas, PEN, 0.8)
    canvas.rect(
        left + width * 0.15, bottom + height * 0.1, width * 0.7, height * 0.4, stroke=1, fill=0
    )


def draw_microphone(canvas: Canvas, width: float, height: float) -> None:
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(METAL)
    canvas.circle(0, height * 0.22, width * 0.3, stroke=1, fill=1)
    stroke_style(canvas, GLASS, 0.7)  # the mesh
    for offset in (-0.12, 0.0, 0.12):
        canvas.line(-width * 0.28, height * (0.22 + offset), width * 0.28, height * (0.22 + offset))
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(PEN)
    canvas.roundRect(
        -width * 0.12, -height * 0.34, width * 0.24, height * 0.38, width * 0.06, stroke=1, fill=1
    )
    canvas.line(0, -height * 0.34, 0, -height * 0.44)
    canvas.line(-width * 0.25, -height * 0.46, width * 0.25, -height * 0.46)


def draw_rope_coil(canvas: Canvas, width: float, height: float) -> None:
    unit = min(width, height)
    stroke_style(canvas, KRAFT, unit * 0.1)
    for share in (0.4, 0.28, 0.16):
        canvas.ellipse(-unit * share, -unit * share, unit * share, unit * share, stroke=1, fill=0)
    stroke_style(canvas, INK, 0.6)  # twist marks on the outer ring
    for mark in range(10):
        angle = math.tau * mark / 10
        canvas.line(math.cos(angle) * unit * 0.36, math.sin(angle) * unit * 0.36,
                    math.cos(angle) * unit * 0.44, math.sin(angle) * unit * 0.44)  # fmt: skip
    stroke_style(canvas, KRAFT, unit * 0.1)
    canvas.line(unit * 0.4, 0, unit * 0.48, -unit * 0.4)  # the loose end


def draw_knife(canvas: Canvas, width: float, height: float) -> None:
    left = -width / 2
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(GLASS)
    blade = canvas.beginPath()
    blade.moveTo(left + width * 0.38, height * 0.3)
    blade.lineTo(-left, height * 0.0)
    blade.lineTo(left + width * 0.38, -height * 0.3)
    blade.close()
    canvas.drawPath(blade, stroke=1, fill=1)
    canvas.setFillGray(PEN)
    canvas.roundRect(
        left, -height * 0.22, width * 0.4, height * 0.44, height * 0.1, stroke=1, fill=1
    )


def draw_bottle(canvas: Canvas, width: float, height: float) -> None:
    bottom = -height / 2
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(GLASS)
    canvas.roundRect(-width / 2, bottom, width, height * 0.58, width * 0.2, stroke=1, fill=1)
    canvas.rect(-width * 0.17, bottom + height * 0.56, width * 0.34, height * 0.3, stroke=1, fill=1)
    canvas.setFillGray(PEN + 0.2)
    canvas.rect(
        -width * 0.4, bottom + height * 0.12, width * 0.8, height * 0.2, stroke=0, fill=1
    )  # label
    canvas.setFillGray(KRAFT)
    canvas.rect(
        -width * 0.2, bottom + height * 0.86, width * 0.4, height * 0.12, stroke=1, fill=1
    )  # cork


def draw_wrench(canvas: Canvas, width: float, height: float) -> None:
    unit = min(width, height)
    stroke_style(canvas, METAL, unit * 0.14)
    canvas.line(-unit * 0.3, -unit * 0.3, unit * 0.18, unit * 0.18)
    stroke_style(canvas, METAL, unit * 0.1)  # the open jaw
    canvas.arc(unit * 0.08, unit * 0.08, unit * 0.46, unit * 0.46, 40, 270)
    stroke_style(canvas, INK, 0.8)
    canvas.circle(-unit * 0.32, -unit * 0.32, unit * 0.06, stroke=1, fill=0)


def draw_gem(canvas: Canvas, width: float, height: float) -> None:
    left, bottom = -width / 2, -height / 2
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(GLASS)
    outline = canvas.beginPath()
    outline.moveTo(left + width * 0.2, height * 0.5)
    outline.lineTo(-left - width * 0.2, height * 0.5)
    outline.lineTo(-left, height * 0.12)
    outline.lineTo(0, bottom)
    outline.lineTo(left, height * 0.12)
    outline.close()
    canvas.drawPath(outline, stroke=1, fill=1)
    stroke_style(canvas, PEN, 0.7)  # facets
    canvas.line(left, height * 0.12, -left, height * 0.12)
    canvas.line(left + width * 0.2, height * 0.5, 0, height * 0.12)
    canvas.line(-left - width * 0.2, height * 0.5, 0, height * 0.12)
    canvas.line(0, height * 0.12, 0, bottom)


def draw_key(canvas: Canvas, width: float, height: float) -> None:
    left = -width / 2
    stroke_style(canvas, BRASS, height * 0.18)
    canvas.circle(left + height * 0.4, 0, height * 0.3, stroke=1, fill=0)
    canvas.line(left + height * 0.7, 0, -left, 0)
    canvas.line(-left - width * 0.08, 0, -left - width * 0.08, -height * 0.35)
    canvas.line(-left - width * 0.2, 0, -left - width * 0.2, -height * 0.25)
    stroke_style(canvas, INK, 0.7)
    canvas.circle(left + height * 0.4, 0, height * 0.39, stroke=1, fill=0)


def draw_candlestick(canvas: Canvas, width: float, height: float) -> None:
    bottom = -height / 2
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(PAPER)
    canvas.rect(
        -width * 0.18, bottom + height * 0.3, width * 0.36, height * 0.4, stroke=1, fill=1
    )  # wax
    canvas.setFillGray(BRASS)
    canvas.rect(
        -width * 0.4, bottom + height * 0.22, width * 0.8, height * 0.08, stroke=1, fill=1
    )  # dish
    canvas.rect(
        -width * 0.07, bottom + height * 0.08, width * 0.14, height * 0.14, stroke=1, fill=1
    )  # stem
    canvas.rect(-width * 0.35, bottom, width * 0.7, height * 0.08, stroke=1, fill=1)  # foot
    flame = canvas.beginPath()
    flame.moveTo(0, bottom + height * 0.98)
    flame.curveTo(
        width * 0.28,
        bottom + height * 0.8,
        width * 0.12,
        bottom + height * 0.7,
        0,
        bottom + height * 0.7,
    )
    flame.curveTo(
        -width * 0.12,
        bottom + height * 0.7,
        -width * 0.28,
        bottom + height * 0.8,
        0,
        bottom + height * 0.98,
    )
    canvas.setFillGray(PEN)
    canvas.drawPath(flame, stroke=1, fill=1)


def draw_trophy(canvas: Canvas, width: float, height: float) -> None:
    bottom = -height / 2
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(BRASS)
    cup = canvas.beginPath()
    cup.moveTo(-width * 0.3, bottom + height * 0.98)
    cup.lineTo(width * 0.3, bottom + height * 0.98)
    cup.curveTo(
        width * 0.3,
        bottom + height * 0.55,
        width * 0.1,
        bottom + height * 0.5,
        0,
        bottom + height * 0.5,
    )
    cup.curveTo(
        -width * 0.1,
        bottom + height * 0.5,
        -width * 0.3,
        bottom + height * 0.55,
        -width * 0.3,
        bottom + height * 0.98,
    )
    canvas.drawPath(cup, stroke=1, fill=1)
    stroke_style(canvas, BRASS, height * 0.04)  # handles
    canvas.arc(-width * 0.5, bottom + height * 0.6, -width * 0.2, bottom + height * 0.95, 90, 180)
    canvas.arc(width * 0.2, bottom + height * 0.6, width * 0.5, bottom + height * 0.95, 270, 180)
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(BRASS)
    canvas.rect(-width * 0.06, bottom + height * 0.2, width * 0.12, height * 0.3, stroke=1, fill=1)
    canvas.setFillGray(PEN)
    canvas.rect(-width * 0.28, bottom, width * 0.56, height * 0.2, stroke=1, fill=1)


_CRUISE = {prop.name: prop for prop in CRUISE_PROPS}

# Every tag of cruise.v3's [narrative] list but "plain", which means no prop on purpose.
TAG_PROPS: dict[str, Prop] = {
    "kitchen": Prop("pot", draw_pot, 1.3, (28, 62)),
    "books": Prop("book stack", draw_book_stack, 1.3, (30, 66)),
    "dance": Prop("music note", draw_music_note, 0.9, (22, 46)),
    "cards": Prop("playing cards", draw_fanned_cards, 1.0, (28, 60)),
    "helm": _CRUISE["ship's wheel"],
    "water": _CRUISE["waves"],
    "cabin": Prop("cabin door", draw_cabin_door, 0.6, (22, 48)),
    "stage": Prop("microphone", draw_microphone, 0.6, (22, 46)),
    "rope": Prop("rope coil", draw_rope_coil, 1.0, (28, 60)),
    "blade": Prop("knife", draw_knife, 2.4, (40, 90)),
    "bottle": Prop("bottle", draw_bottle, 0.4, (16, 34)),
    "tool": Prop("wrench", draw_wrench, 1.0, (28, 60)),
    "jewel": Prop("gem", draw_gem, 1.2, (24, 50)),
    "key": Prop("key", draw_key, 2.2, (40, 84)),
    "candle": Prop("candlestick", draw_candlestick, 0.5, (16, 36)),
    "trophy": Prop("trophy", draw_trophy, 0.85, (24, 54)),
}
