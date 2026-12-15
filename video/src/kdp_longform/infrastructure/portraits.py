"""Suspect portraits in one fixed style: flat shapes, a thick outline, one prop from the role.

A portrait takes only the suspect's slot in the list and the role's prop. It cannot know the
solution, so nothing in it can point at the culprit. Every portrait gets the same size and detail.
"""

import math

from PIL import Image, ImageDraw

from kdp_longform.application.case_theme import Palette, mix
from kdp_longform.infrastructure.case_art import OUTLINE, SCALE, rgb

SKINS = ((246, 208, 180), (204, 146, 108), (232, 184, 150), (150, 102, 76), (224, 170, 130))
HAIRS = ((92, 50, 30), (36, 30, 34), (178, 128, 58), (150, 150, 158), (128, 48, 30))
STYLES = ("short", "bob", "curly", "bun", "side")


def portrait(palette: Palette, slot: int, prop: str, side: int = 400) -> Image.Image:
    """A bust in a round frame, on a transparent ground."""
    size = side * SCALE
    unit = size / 100
    pen = _Pen(size, unit)
    clothes = (
        palette.accent,
        palette.mid,
        mix(palette.accent, palette.mid, 0.5),
        mix(palette.text, palette.mid, 0.45),
        mix(palette.accent, "#000000", 0.35),
    )[slot % 5]
    skin, hair = SKINS[slot % 5], HAIRS[(slot + 1) % 5]
    style = STYLES[slot % 5]
    ground = rgb(mix(palette.text, palette.mid, 0.25))
    pen.ellipse((2, 2, 98, 98), ground, width=0)
    _hair_behind(pen, style, hair)
    pen.rounded((24, 68, 76, 112), 20, rgb(clothes))  # shoulders
    pen.rounded((43, 56, 57, 74), 4, skin)  # neck
    pen.ellipse((30, 20, 70, 66), skin)
    _hair_front(pen, style, hair)
    for x in (41, 55):
        pen.ellipse((x, 41, x + 4.4, 46), (30, 22, 30), width=0)
        pen.line((x - 1, 37, x + 6, 37), width=1.6)
    pen.arc((43, 48, 57, 59), 25, 155, width=1.8)
    _PROPS.get(prop, _no_prop)(pen, rgb(palette.accent), skin)
    pen.draw.ellipse(
        (2 * unit, 2 * unit, 98 * unit, 98 * unit), outline=OUTLINE, width=round(3 * unit)
    )
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((2 * unit, 2 * unit, 98 * unit, 98 * unit), fill=255)
    cut = Image.new("RGBA", (size, size))
    cut.paste(pen.image, (0, 0), mask)
    return cut.resize((side, side), Image.Resampling.LANCZOS)


def prop_sprite(prop: str, side: int, accent: str = "#c8a060") -> Image.Image:
    """The prop alone, in the 100 x 100 box of a portrait, so it lands where a portrait draws it.
    The board faces share it (ADR 0023 draws its outline from the rig layers instead)."""
    size = side * SCALE
    pen = _Pen(size, size / 100)
    _PROPS.get(prop, _no_prop)(pen, rgb(accent), SKINS[0])
    return pen.image.resize((side, side), Image.Resampling.LANCZOS)


def has_prop(prop: str) -> bool:
    return prop in _PROPS and prop != "none"


def figure_portrait(
    palette: Palette, figure: Image.Image, top: float, height: float, side: int = 400
) -> Image.Image:
    """A format 4 suspect figure in the same round frame. `top` and `height` are shares of the
    picture, and the window is centred, so every suspect is framed alike."""
    size = side * SCALE
    window = figure.height * height
    left, upper = (figure.width - window) / 2, figure.height * top
    box = (round(left), round(upper), round(left + window), round(upper + window))
    bust = figure.crop(box).resize((size, size), Image.Resampling.LANCZOS)
    ring = (size * 0.02, size * 0.02, size * 0.98, size * 0.98)
    picture = Image.new("RGBA", (size, size), (*rgb(mix(palette.text, palette.mid, 0.25)), 255))
    picture.alpha_composite(bust)
    ImageDraw.Draw(picture).ellipse(ring, outline=OUTLINE, width=round(size * 0.03))
    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse(ring, fill=255)
    cut = Image.new("RGBA", (size, size))
    cut.paste(picture, (0, 0), mask)
    return cut.resize((side, side), Image.Resampling.LANCZOS)


class _Pen:
    """Drawing in a 100 x 100 box. Every shape gets the same outline."""

    def __init__(self, size: int, unit: float) -> None:
        self.image = Image.new("RGBA", (size, size))
        self.draw = ImageDraw.Draw(self.image)
        self.unit = unit

    def _at(self, values):
        return [value * self.unit for value in values]

    def _width(self, width: float) -> int:
        return round(width * self.unit)

    def ellipse(self, box, fill, width: float = 2.2) -> None:
        self.draw.ellipse(self._at(box), fill=fill, outline=OUTLINE, width=self._width(width))

    def rounded(self, box, radius: float, fill, width: float = 2.2) -> None:
        self.draw.rounded_rectangle(
            self._at(box),
            radius=radius * self.unit,
            fill=fill,
            outline=OUTLINE,
            width=self._width(width),
        )

    def polygon(self, points, fill, width: float = 2.2) -> None:
        self.draw.polygon(self._at(points), fill=fill, outline=OUTLINE, width=self._width(width))

    def line(self, points, width: float = 2.2, fill=OUTLINE) -> None:
        self.draw.line(self._at(points), fill=fill, width=self._width(width), joint="curve")

    def arc(self, box, start, end, width: float = 2.2, fill=OUTLINE) -> None:
        self.draw.arc(self._at(box), start, end, fill=fill, width=self._width(width))


def _hair_behind(pen: _Pen, style: str, hair) -> None:
    if style == "bob":
        pen.rounded((24, 22, 76, 64), 20, hair)
    elif style == "curly":
        for x, y in (
            (24, 26),
            (22, 40),
            (26, 52),
            (62, 26),
            (66, 40),
            (62, 52),
            (34, 14),
            (52, 14),
        ):
            pen.ellipse((x, y, x + 16, y + 16), hair)
    elif style == "bun":
        pen.ellipse((40, 6, 60, 26), hair)


def _hair_front(pen: _Pen, style: str, hair) -> None:
    if style == "side":
        pen.polygon((29, 38, 32, 22, 50, 15, 68, 22, 71, 36, 60, 28, 40, 32, 33, 46), hair)
    else:
        pen.draw.chord(
            pen._at((30, 19, 70, 52)), 180, 360, fill=hair, outline=OUTLINE, width=pen._width(2.2)
        )


# ----- one prop per role -------------------------------------------------------------------------

BRASS, STEEL, PAPER = (222, 172, 66), (170, 180, 196), (250, 242, 222)
WOOD, RED, NAVY, STRAW = (128, 82, 48), (200, 48, 66), (36, 52, 92), (226, 190, 110)


def _no_prop(pen, accent, skin) -> None:
    pen.line((50, 74, 50, 96), width=1.8)


def _headset(pen, accent, skin) -> None:
    pen.arc((27, 14, 73, 62), 180, 360, width=4)
    pen.rounded((25, 38, 34, 52), 3, STEEL)
    pen.rounded((66, 38, 75, 52), 3, STEEL)
    pen.line((29, 50, 34, 60, 44, 61), width=2.2)
    pen.ellipse((42, 58, 49, 64), (50, 50, 60))


def _clipboard(pen, accent, skin) -> None:
    pen.rounded((56, 66, 82, 96), 3, WOOD)
    pen.rounded((59, 71, 79, 93), 1, PAPER, width=1.2)
    pen.rounded((64, 63, 74, 70), 2, STEEL)
    for y in (77, 82, 87):
        pen.line((62, y, 76, y), width=1)


def _tiara(pen, accent, skin) -> None:
    pen.polygon((36, 23, 39, 12, 45, 19, 50, 8, 55, 19, 61, 12, 64, 23), BRASS)
    pen.ellipse((47, 14, 53, 20), RED, width=1)
    pen.arc((36, 62, 64, 80), 20, 160, width=2, fill=BRASS)


def _script(pen, accent, skin) -> None:
    pen.polygon((20, 70, 46, 66, 48, 96, 22, 98), PAPER)
    for y in (75, 81, 87):
        pen.line((26, y, 42, y - 2), width=1)


def _quill(pen, accent, skin) -> None:
    pen.polygon((62, 92, 70, 66, 86, 50, 82, 68, 72, 80), PAPER)
    pen.line((60, 96, 82, 56), width=1.4)


def _rope(pen, accent, skin) -> None:
    for inset in (0, 5, 10):
        pen.arc((56 + inset, 66 + inset, 90 - inset, 96 - inset), 0, 360, width=3, fill=STRAW)
    pen.rounded((16, 78, 34, 94), 6, WOOD)


def _bowtie(pen, accent, skin) -> None:
    pen.polygon((36, 68, 50, 75, 36, 82), (24, 20, 30))
    pen.polygon((64, 68, 50, 75, 64, 82), (24, 20, 30))
    pen.ellipse((46, 71, 54, 79), (24, 20, 30))


def _apron(pen, accent, skin) -> None:
    pen.rounded((36, 78, 64, 112), 4, PAPER)
    pen.line((36, 78, 32, 68), width=2.4)
    pen.line((64, 78, 68, 68), width=2.4)
    pen.rounded((42, 18, 58, 25), 3, PAPER)


def _keys(pen, accent, skin) -> None:
    pen.arc((58, 66, 76, 84), 0, 360, width=3, fill=BRASS)
    for x in (62, 70):
        pen.line((x, 82, x, 96), width=3.4, fill=BRASS)
        pen.line((x, 92, x + 5, 92), width=2.6, fill=BRASS)


def _goggles(pen, accent, skin) -> None:
    pen.line((29, 28, 71, 28), width=3)
    pen.ellipse((35, 22, 49, 35), (150, 214, 236))
    pen.ellipse((51, 22, 65, 35), (150, 214, 236))


def _violin(pen, accent, skin) -> None:
    pen.ellipse((60, 74, 80, 94), WOOD)
    pen.ellipse((64, 64, 78, 80), WOOD)
    pen.line((71, 66, 84, 46), width=3.4)
    pen.line((56, 60, 90, 92), width=1.4)


def _gavel(pen, accent, skin) -> None:
    pen.line((62, 94, 76, 74), width=4.4, fill=WOOD)
    pen.polygon((66, 66, 74, 60, 88, 76, 80, 82), WOOD)
    pen.rounded((40, 70, 60, 84), 2, PAPER)


def _oilcan(pen, accent, skin) -> None:
    pen.rounded((58, 76, 78, 96), 3, STEEL)
    pen.line((74, 76, 90, 60), width=3, fill=STEEL)
    pen.arc((52, 78, 62, 92), 90, 270, width=2.4)


def _captain(pen, accent, skin) -> None:
    pen.rounded((30, 12, 70, 26), 8, NAVY)
    pen.rounded((28, 23, 72, 30), 3, (24, 20, 30))
    pen.ellipse((46, 14, 54, 22), BRASS, width=1.2)


def _wrench(pen, accent, skin) -> None:
    pen.line((62, 94, 80, 66), width=5, fill=STEEL)
    pen.arc((72, 56, 90, 74), 330, 270, width=4.4, fill=STEEL)


def _spyglass(pen, accent, skin) -> None:
    # Three fat sections and a pale lens, so it can only read as a telescope.
    pen.polygon((48, 86, 58, 79, 64, 88, 54, 95), BRASS)
    pen.polygon((56, 76, 72, 65, 81, 78, 65, 89), BRASS)
    pen.polygon((70, 60, 86, 49, 98, 67, 82, 78), BRASS)
    pen.ellipse((82, 48, 98, 68), (186, 222, 238))


def _strawhat(pen, accent, skin) -> None:
    pen.ellipse((18, 20, 82, 34), STRAW)
    pen.rounded((34, 8, 66, 28), 10, STRAW)
    pen.line((35, 23, 65, 23), width=3, fill=RED)


def _magnifier(pen, accent, skin) -> None:
    pen.line((74, 82, 88, 96), width=4.4)
    pen.ellipse((56, 64, 78, 86), (196, 232, 255), width=3)


def _coin(pen, accent, skin) -> None:
    pen.ellipse((58, 74, 76, 92), BRASS)
    pen.ellipse((68, 66, 86, 84), BRASS)
    pen.line((77, 71, 77, 79), width=1.6)


def _book(pen, accent, skin) -> None:
    pen.rounded((54, 70, 82, 96), 2, RED)
    pen.line((60, 70, 60, 96), width=1.8)
    pen.line((64, 78, 76, 78), width=2, fill=BRASS)


def _brush(pen, accent, skin) -> None:
    pen.line((60, 96, 80, 66), width=3.4, fill=WOOD)
    pen.polygon((76, 68, 84, 54, 90, 62, 82, 72), RED)
    pen.ellipse((18, 76, 42, 94), PAPER)
    for x, colour in ((23, RED), (29, BRASS), (35, NAVY)):
        pen.ellipse((x, 80, x + 5, 85), colour, width=0.8)


def _orb(pen, accent, skin) -> None:
    pen.polygon((56, 96, 62, 88, 80, 88, 86, 96), BRASS)
    pen.ellipse((58, 66, 84, 90), (186, 160, 236))
    pen.arc((63, 70, 75, 82), 180, 270, width=2, fill=(255, 255, 255))


def _balls(pen, accent, skin) -> None:
    for x, y, colour in ((16, 56, RED), (74, 50, BRASS), (66, 80, (96, 190, 214))):
        pen.ellipse((x, y, x + 15, y + 15), colour)


def _lantern(pen, accent, skin) -> None:
    pen.arc((64, 60, 78, 76), 180, 360, width=2.4)
    pen.rounded((60, 68, 82, 94), 5, (255, 220, 130))
    pen.line((60, 74, 82, 74), width=2)
    pen.line((71, 68, 71, 94), width=1.4)


def _chefhat(pen, accent, skin) -> None:
    for x in (30, 42, 54):
        pen.ellipse((x, 4, x + 16, 22), PAPER)
    pen.rounded((35, 16, 65, 29), 2, PAPER)


def _stethoscope(pen, accent, skin) -> None:
    pen.arc((38, 56, 62, 88), 0, 180, width=2.6, fill=STEEL)
    pen.ellipse((56, 84, 66, 94), STEEL)


def _badge_star(pen, accent, skin) -> None:
    points = []
    for i in range(10):
        angle = math.pi * i / 5 - math.pi / 2
        reach = 11 if i % 2 == 0 else 5
        points += [64 + reach * math.cos(angle), 82 + reach * math.sin(angle)]
    pen.polygon(points, BRASS)


def _cards(pen, accent, skin) -> None:
    pen.polygon((56, 72, 70, 68, 74, 92, 60, 96), PAPER)
    pen.polygon((68, 70, 82, 74, 76, 98, 62, 94), PAPER)
    pen.ellipse((69, 80, 75, 86), RED, width=0)


def _pan(pen, accent, skin) -> None:
    pen.ellipse((52, 76, 88, 92), STEEL)
    for x in (62, 70, 76):
        pen.ellipse((x, 81, x + 4, 85), BRASS, width=0.8)


def _satchel(pen, accent, skin) -> None:
    pen.line((30, 68, 70, 92), width=4, fill=WOOD)
    pen.rounded((56, 78, 82, 98), 4, WOOD)
    pen.rounded((56, 78, 82, 86), 3, (160, 108, 66))


def _veil(pen, accent, skin) -> None:
    pen.polygon((28, 56, 22, 28, 36, 12, 64, 12, 78, 28, 72, 56, 68, 30, 50, 22, 32, 30), NAVY)
    pen.line((50, 76, 50, 90), width=3, fill=BRASS)
    pen.line((44, 81, 56, 81), width=3, fill=BRASS)


def _jester(pen, accent, skin) -> None:
    pen.polygon((30, 28, 16, 10, 40, 18, 50, 2, 60, 18, 84, 10, 70, 28), RED)
    for x, y in ((16, 10), (50, 3), (84, 10)):
        pen.ellipse((x - 4, y - 3, x + 4, y + 5), BRASS)


def _medal(pen, accent, skin) -> None:
    pen.polygon((58, 70, 68, 70, 65, 84, 61, 84), RED)
    pen.ellipse((56, 80, 70, 94), BRASS)
    pen.arc((40, 46, 60, 58), 200, 340, width=3.4)


def _laurel(pen, accent, skin) -> None:
    for x, y in ((29, 30), (31, 23), (36, 18), (58, 17), (64, 22), (67, 30)):
        pen.ellipse((x, y, x + 7, y + 5), (110, 160, 80), width=1.2)


_PROPS = {
    "none": _no_prop,
    "headset": _headset,
    "clipboard": _clipboard,
    "tiara": _tiara,
    "script": _script,
    "quill": _quill,
    "rope": _rope,
    "bowtie": _bowtie,
    "apron": _apron,
    "keys": _keys,
    "goggles": _goggles,
    "violin": _violin,
    "gavel": _gavel,
    "oilcan": _oilcan,
    "captain": _captain,
    "wrench": _wrench,
    "spyglass": _spyglass,
    "strawhat": _strawhat,
    "magnifier": _magnifier,
    "coin": _coin,
    "book": _book,
    "brush": _brush,
    "orb": _orb,
    "balls": _balls,
    "lantern": _lantern,
    "chefhat": _chefhat,
    "stethoscope": _stethoscope,
    "star": _badge_star,
    "cards": _cards,
    "pan": _pan,
    "satchel": _satchel,
    "veil": _veil,
    "jester": _jester,
    "medal": _medal,
    "laurel": _laurel,
}
