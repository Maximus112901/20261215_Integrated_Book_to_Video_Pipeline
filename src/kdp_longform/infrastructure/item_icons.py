"""Item card icons: flat silhouettes drawn in code from the pack's item tags (ADR 0010).

The shapes are this project's own work. They are code and not files, so the licence gate has
nothing to check. A tag that has no shape here, such as one the factory adds later, draws the plain
icon. An icon is a mask, and the caller chooses its colour.
"""

from collections.abc import Callable

from PIL import Image, ImageDraw

SUPERSAMPLE = 4  # shapes are drawn large and shrunk, so their edges are smooth
UNIT = 100  # every shape is drawn on a 100 x 100 square


class _Pen:
    """Draws in unit coordinates on a larger canvas."""

    def __init__(self, canvas: Image.Image) -> None:
        self._draw = ImageDraw.Draw(canvas)
        self._scale = canvas.width / UNIT

    def _at(self, values):
        return [value * self._scale for value in values]

    def polygon(self, points, fill):
        self._draw.polygon([(x * self._scale, y * self._scale) for x, y in points], fill=fill)

    def rectangle(self, box, fill):
        self._draw.rectangle(self._at(box), fill=fill)

    def rounded_rectangle(self, box, radius, fill):
        self._draw.rounded_rectangle(self._at(box), radius * self._scale, fill=fill)

    def ellipse(self, box, fill=None, outline=None, width=1):
        self._draw.ellipse(
            self._at(box), fill=fill, outline=outline, width=round(width * self._scale)
        )

    def line(self, points, fill, width):
        self._draw.line(self._at(points), fill=fill, width=round(width * self._scale))

    def arc(self, box, start, end, fill, width):
        self._draw.arc(self._at(box), start, end, fill=fill, width=round(width * self._scale))


def _blade(draw: _Pen) -> None:
    draw.polygon([(50, 4), (61, 54), (39, 54)], fill=255)
    draw.rectangle((28, 54, 72, 62), fill=255)
    draw.rectangle((44, 62, 56, 86), fill=255)
    draw.ellipse((43, 84, 57, 98), fill=255)


def _candle(draw: _Pen) -> None:
    draw.polygon([(50, 4), (61, 22), (50, 36), (39, 22)], fill=255)
    draw.rectangle((38, 42, 62, 88), fill=255)
    draw.rectangle((26, 88, 74, 96), fill=255)


def _rope(draw: _Pen) -> None:
    # Three stacked turns of a coil of rope.
    for top in (8, 34, 60):
        draw.ellipse((8, top, 92, top + 32), outline=255, width=9)


def _tool(draw: _Pen) -> None:
    draw.rounded_rectangle((20, 8, 80, 34), radius=6, fill=255)
    draw.rectangle((43, 34, 57, 94), fill=255)


def _trophy(draw: _Pen) -> None:
    draw.polygon([(26, 8), (74, 8), (70, 44), (58, 58), (42, 58), (30, 44)], fill=255)
    draw.ellipse((6, 14, 34, 42), outline=255, width=7)
    draw.ellipse((66, 14, 94, 42), outline=255, width=7)
    draw.rectangle((45, 58, 55, 76), fill=255)
    draw.rectangle((28, 76, 72, 92), fill=255)


def _bottle(draw: _Pen) -> None:
    draw.rectangle((42, 4, 58, 34), fill=255)
    draw.polygon([(42, 34), (58, 34), (72, 52), (72, 94), (28, 94), (28, 52)], fill=255)


def _plain(draw: _Pen) -> None:
    draw.rounded_rectangle((14, 28, 86, 90), radius=10, fill=255)
    draw.arc((32, 6, 68, 50), 180, 360, fill=255, width=8)


SHAPES: dict[str, Callable[[_Pen], None]] = {
    "blade": _blade,
    "candle": _candle,
    "rope": _rope,
    "tool": _tool,
    "trophy": _trophy,
    "bottle": _bottle,
    "plain": _plain,
}


class ItemIcons:
    def __init__(self) -> None:
        self._masks: dict[tuple[str, int], Image.Image] = {}
        self._locked: dict[tuple[str, int, int], Image.Image] = {}

    def mask(self, tag: str, size: int) -> Image.Image:
        """The icon as an `L` mask, `size` pixels square."""
        key = (tag if tag in SHAPES else "plain", size)
        if key not in self._masks:
            large = Image.new("L", (UNIT * SUPERSAMPLE,) * 2, 0)
            SHAPES[key[0]](_Pen(large))
            self._masks[key] = large.resize((size, size), Image.Resampling.LANCZOS)
        return self._masks[key]

    def locked_mask(self, tag: str, size: int, block_px: int) -> Image.Image:
        """The icon pixelated into blocks of about `block_px` pixels."""
        key = (tag if tag in SHAPES else "plain", size, block_px)
        if key not in self._locked:
            blocks = max(1, size // max(1, block_px))
            small = self.mask(tag, size).resize((blocks, blocks), Image.Resampling.BOX)
            self._locked[key] = small.resize((size, size), Image.Resampling.NEAREST)
        return self._locked[key]
