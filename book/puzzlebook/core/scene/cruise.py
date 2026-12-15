"""Cruise props, the theme set that doubles as the template for the next theme.

A theme module holds `Prop`s and nothing else: add a file like this one, list its props in
`themes.py`, and every story page picks them up. Drawn in code in greys, no outside art.
"""

import math

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.core.scene.palette import (
    BRASS,
    GLASS,
    INK,
    KRAFT,
    KRAFT_EDGE,
    METAL,
    PAPER,
    PEN,
    SHADOW,
)
from puzzlebook.core.scene.props import Prop, stroke_style, wave_points


def draw_life_ring(canvas: Canvas, width: float, height: float) -> None:
    radius = min(width, height) / 2
    band = radius * 0.5
    stroke_style(canvas, PAPER, band)
    canvas.circle(0, 0, radius - band / 2, stroke=1, fill=0)
    stroke_style(canvas, PEN, band)
    for quarter in range(4):
        middle = radius - band / 2
        canvas.arc(-middle, -middle, middle, middle, quarter * 90 + 12, 66)
    stroke_style(canvas, INK, 0.9)
    canvas.circle(0, 0, radius, stroke=1, fill=0)
    canvas.circle(0, 0, radius - band, stroke=1, fill=0)


def draw_anchor(canvas: Canvas, width: float, height: float) -> None:
    unit = min(width, height)
    stroke_style(canvas, PEN, unit * 0.075)
    canvas.line(0, -unit * 0.34, 0, unit * 0.3)
    canvas.line(-unit * 0.2, unit * 0.16, unit * 0.2, unit * 0.16)  # the stock
    arm = unit * 0.34
    canvas.arc(-arm, -unit * 0.34 - arm * 0.35, arm, -unit * 0.34 + arm * 1.65, 205, 130)
    canvas.line(-arm * 0.9, -unit * 0.17, -arm * 1.05, -unit * 0.05)  # the flukes
    canvas.line(arm * 0.9, -unit * 0.17, arm * 1.05, -unit * 0.05)
    stroke_style(canvas, PEN, unit * 0.05)
    canvas.circle(0, unit * 0.38, unit * 0.075, stroke=1, fill=0)


def draw_ship_wheel(canvas: Canvas, width: float, height: float) -> None:
    unit = min(width, height)
    rim = unit * 0.3
    stroke_style(canvas, PEN, unit * 0.07)
    canvas.circle(0, 0, rim, stroke=1, fill=0)
    stroke_style(canvas, PEN, unit * 0.05)
    for spoke in range(8):
        angle = math.tau * spoke / 8
        canvas.line(0, 0, math.cos(angle) * unit * 0.48, math.sin(angle) * unit * 0.48)
    canvas.setFillGray(BRASS)
    stroke_style(canvas, INK, 0.8)
    canvas.circle(0, 0, unit * 0.09, stroke=1, fill=1)


def draw_porthole(canvas: Canvas, width: float, height: float) -> None:
    radius = min(width, height) / 2
    canvas.setFillGray(BRASS)
    stroke_style(canvas, INK, 1)
    canvas.circle(0, 0, radius, stroke=1, fill=1)
    canvas.setFillGray(GLASS)
    canvas.circle(0, 0, radius * 0.68, stroke=1, fill=1)
    for bolt in range(8):
        angle = math.tau * bolt / 8
        canvas.setFillGray(METAL)
        canvas.circle(
            math.cos(angle) * radius * 0.84,
            math.sin(angle) * radius * 0.84,
            radius * 0.06,
            stroke=0,
            fill=1,
        )
    stroke_style(canvas, PEN, 1)  # a wave seen through the glass, and a glint
    inside = radius * 0.5
    points = wave_points(inside * 1.6, inside * 0.1, 1.5)
    path = canvas.beginPath()
    path.moveTo(points[0][0], points[0][1] - inside * 0.2)
    for point_x, point_y in points[1:]:
        path.lineTo(point_x, point_y - inside * 0.2)
    canvas.drawPath(path, stroke=1, fill=0)
    canvas.arc(-inside, -inside, inside, inside, 100, 40)


def draw_luggage_tag(canvas: Canvas, width: float, height: float) -> None:
    left, bottom = -width / 2, -height / 2
    canvas.setFillGray(SHADOW)
    canvas.roundRect(left + 2, bottom - 2, width, height * 0.82, width * 0.12, stroke=0, fill=1)
    canvas.setFillGray(KRAFT)
    stroke_style(canvas, KRAFT_EDGE, 1)
    canvas.roundRect(left, bottom, width, height * 0.82, width * 0.12, stroke=1, fill=1)
    canvas.setFillGray(PAPER)
    canvas.circle(0, bottom + height * 0.7, width * 0.09, stroke=1, fill=1)
    stroke_style(canvas, KRAFT_EDGE, 0.8)  # the loop of string
    canvas.circle(0, bottom + height * 0.88, height * 0.08, stroke=1, fill=0)
    stroke_style(canvas, KRAFT_EDGE, 0.9)  # scribbled lines stand in for the address
    for row in range(3):
        line_y = bottom + height * (0.45 - row * 0.12)
        canvas.line(left + width * 0.18, line_y, -left - width * 0.18, line_y)


def draw_boarding_pass(canvas: Canvas, width: float, height: float) -> None:
    left, bottom = -width / 2, -height / 2
    canvas.setFillGray(SHADOW)
    canvas.rect(left + 2, bottom - 2, width, height, stroke=0, fill=1)
    canvas.setFillGray(PAPER)
    stroke_style(canvas, INK, 0.8)
    canvas.rect(left, bottom, width, height, stroke=1, fill=1)
    stub = left + width * 0.72
    canvas.setDash(2, 2)
    canvas.line(stub, bottom, stub, -bottom)
    canvas.setDash()
    canvas.setFillGray(PEN)
    canvas.rect(left, -bottom - height * 0.22, width * 0.72, height * 0.22, stroke=0, fill=1)
    stroke_style(canvas, KRAFT_EDGE, 1)
    for row in range(2):
        line_y = bottom + height * (0.5 - row * 0.18)
        canvas.line(left + width * 0.06, line_y, left + width * (0.5 - row * 0.1), line_y)
    stroke_style(canvas, INK, 0.9)  # the barcode on the stub
    for bar in range(7):
        bar_x = stub + width * 0.04 + bar * width * 0.03
        canvas.line(bar_x, bottom + height * 0.15, bar_x, -bottom - height * 0.15)


def draw_cocktail(canvas: Canvas, width: float, height: float) -> None:
    unit = min(width, height)
    bowl = unit * 0.32
    canvas.setFillGray(GLASS)
    stroke_style(canvas, INK, 0.9)
    glass = canvas.beginPath()
    glass.moveTo(-bowl, unit * 0.32)
    glass.lineTo(bowl, unit * 0.32)
    glass.lineTo(0, -unit * 0.02)
    glass.close()
    canvas.drawPath(glass, stroke=1, fill=1)
    canvas.setFillGray(PEN + 0.25)
    liquid = canvas.beginPath()
    liquid.moveTo(-bowl * 0.72, unit * 0.2)
    liquid.lineTo(bowl * 0.72, unit * 0.2)
    liquid.lineTo(0, -unit * 0.0)
    liquid.close()
    canvas.drawPath(liquid, stroke=0, fill=1)
    canvas.line(0, -unit * 0.02, 0, -unit * 0.36)
    canvas.line(-bowl * 0.6, -unit * 0.36, bowl * 0.6, -unit * 0.36)
    canvas.line(bowl * 0.2, unit * 0.12, bowl * 0.9, unit * 0.46)  # the cocktail stick
    canvas.setFillGray(METAL)
    canvas.circle(bowl * 0.2, unit * 0.12, unit * 0.05, stroke=1, fill=1)


def draw_compass_rose(canvas: Canvas, width: float, height: float) -> None:
    radius = min(width, height) / 2
    canvas.setFillGray(PEN)
    stroke_style(canvas, INK, 0.7)
    star = canvas.beginPath()
    for point in range(16):
        reach = (1.0 if point % 4 == 0 else 0.55 if point % 2 == 0 else 0.2) * radius
        angle = math.tau * point / 16 + math.pi / 2
        corner = (math.cos(angle) * reach, math.sin(angle) * reach)
        star.moveTo(*corner) if point == 0 else star.lineTo(*corner)
    star.close()
    canvas.drawPath(star, stroke=1, fill=1)
    canvas.setFillGray(PAPER)
    canvas.circle(0, 0, radius * 0.12, stroke=1, fill=1)
    stroke_style(canvas, INK, 0.6)
    canvas.circle(0, 0, radius * 0.4, stroke=1, fill=0)


def draw_cruise_ship(canvas: Canvas, width: float, height: float) -> None:
    """A small liner side-on: hull, three decks, a funnel and a row of portholes."""
    left, bottom = -width / 2, -height / 2
    stroke_style(canvas, INK, 0.9)
    canvas.setFillGray(PEN)
    hull = canvas.beginPath()
    hull.moveTo(left, bottom + height * 0.36)
    hull.lineTo(-left, bottom + height * 0.36)
    hull.lineTo(-left - width * 0.07, bottom)
    hull.lineTo(left + width * 0.1, bottom)
    hull.close()
    canvas.drawPath(hull, stroke=1, fill=1)
    canvas.setFillGray(PAPER)
    for deck in range(3):
        deck_width = width * (0.7 - deck * 0.16)
        deck_bottom = bottom + height * (0.36 + deck * 0.17)
        canvas.rect(
            -deck_width / 2 - width * 0.03, deck_bottom, deck_width, height * 0.17, stroke=1, fill=1
        )
    canvas.setFillGray(METAL)
    canvas.rect(-width * 0.04, bottom + height * 0.7, width * 0.12, height * 0.28, stroke=1, fill=1)
    canvas.setFillGray(PAPER)
    for porthole in range(7):
        centre_x = left + width * (0.2 + porthole * 0.1)
        canvas.circle(centre_x, bottom + height * 0.2, height * 0.035, stroke=0, fill=1)


def draw_waves(canvas: Canvas, width: float, height: float) -> None:
    for row, offset in enumerate((0.28, 0.0, -0.28)):
        stroke_style(canvas, PEN, 1.4 - row * 0.2)
        shifted = [
            (point_x + row * width * 0.04, point_y + offset * height)
            for point_x, point_y in wave_points(width * 0.92, height * 0.16, 3)
        ]
        path = canvas.beginPath()
        path.moveTo(*shifted[0])
        for point in shifted[1:]:
            path.lineTo(*point)
        canvas.drawPath(path, stroke=1, fill=0)


def draw_seagull(canvas: Canvas, width: float, height: float) -> None:
    stroke_style(canvas, PEN, max(1.2, width * 0.05))
    canvas.arc(-width / 2, -height * 0.2, 0, height * 1.1, 20, 110)
    canvas.arc(0, -height * 0.2, width / 2, height * 1.1, 50, 110)


CRUISE_PROPS: tuple[Prop, ...] = (
    Prop("life ring", draw_life_ring, 1.0, (28, 72)),
    Prop("anchor", draw_anchor, 0.85, (28, 66)),
    Prop("ship's wheel", draw_ship_wheel, 1.0, (30, 70)),
    Prop("porthole", draw_porthole, 1.0, (28, 64)),
    Prop("luggage tag", draw_luggage_tag, 0.55, (22, 64), "base"),
    Prop("boarding pass", draw_boarding_pass, 2.3, (56, 140), "base"),
    Prop("cocktail", draw_cocktail, 0.85, (26, 56), "topper"),
    Prop("compass rose", draw_compass_rose, 1.0, (28, 66), "topper"),
    Prop("cruise ship", draw_cruise_ship, 2.0, (56, 130)),
    Prop("waves", draw_waves, 3.2, (50, 110)),
    Prop("seagull", draw_seagull, 1.8, (22, 40)),
)
