"""The ground of a thumbnail: a dark colour with a glow, a spotlight, a vignette, dust and one
setting cue at the edge beside the grid card. The same inputs always give the same picture."""

import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from kdp_longform.application.release_settings import Hue
from kdp_longform.infrastructure.thumbnail_paint import rgb

LIGHT = (255, 236, 190)
DUST_SEED = 7
DUST_COUNT = 60


def backdrop(
    size: tuple[int, int], hue: Hue, setting: str, focus: tuple[int, int], *, mirrored: bool
) -> Image.Image:
    """`focus` is where the glow is, behind the detective. `mirrored` puts the cue on the right."""
    width, height = size
    canvas = _glow(size, hue, focus)
    _spotlight(canvas, focus[0])
    cue = Image.new("RGBA", size)
    _CUES[setting](ImageDraw.Draw(cue), width, height)
    cue = cue.filter(ImageFilter.GaussianBlur(3))
    canvas.alpha_composite(cue.transpose(Image.Transpose.FLIP_LEFT_RIGHT) if mirrored else cue)
    _dust(canvas, focus[0])
    return canvas


def _glow(size: tuple[int, int], hue: Hue, focus: tuple[int, int]) -> Image.Image:
    width, height = size
    rows, cols = np.mgrid[0:height, 0:width]
    distance = np.sqrt(((cols - focus[0]) / 1.15) ** 2 + (rows - focus[1]) ** 2) / (width * 0.55)
    strength = np.clip(1 - distance, 0, 1) ** 1.6
    base, glow = np.array(rgb(hue.base), float), np.array(rgb(hue.glow), float)
    colours = base + (glow - base) * strength[..., None]
    from_centre = np.hypot(cols / (width / 2) - 1, rows / (height / 2) - 1)
    colours *= (1 - 0.55 * np.clip(from_centre - 0.55, 0, 1))[..., None]  # the vignette
    return Image.fromarray(colours.clip(0, 255).astype(np.uint8)).convert("RGBA")


def _spotlight(canvas: Image.Image, x: int) -> None:
    cone = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(cone).polygon(
        [(x - 80, -20), (x + 100, -20), (x + 300, canvas.height), (x - 280, canvas.height)],
        fill=70,
    )
    light = Image.new("RGBA", canvas.size, LIGHT)
    canvas.paste(light, (0, 0), cone.filter(ImageFilter.GaussianBlur(40)))


def _dust(canvas: Image.Image, x: int) -> None:
    chance = random.Random(DUST_SEED)
    layer = Image.new("RGBA", canvas.size)
    draw = ImageDraw.Draw(layer)
    for _ in range(DUST_COUNT):
        left = chance.randint(x - 260, x + 250)
        top = chance.randint(0, canvas.height - 20)
        radius = chance.choice((1, 1, 2, 3))
        draw.ellipse(
            (left - radius, top - radius, left + radius, top + radius),
            fill=(255, 240, 200, chance.randint(60, 160)),
        )
    canvas.alpha_composite(layer)


def _curtain(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    for i, x in enumerate(range(-40, 90, 26)):
        red = 120 + (i % 2) * 30
        draw.rounded_rectangle((x, -20, x + 30, height + 20), radius=14, fill=(red, 14, 28, 255))


def _bookshelf(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    chance = random.Random(DUST_SEED)
    spines = ((112, 40, 36), (46, 82, 66), (132, 96, 40), (52, 52, 104))
    draw.rectangle((0, 0, 118, height), fill=(40, 24, 16, 255))
    for shelf in range(150, height + 150, 150):
        x = 6
        while x < 100:
            wide, tall = chance.randint(14, 24), chance.randint(95, 130)
            draw.rectangle((x, shelf - tall, x + wide, shelf), fill=(*chance.choice(spines), 255))
            x += wide + 3
        draw.rectangle((0, shelf, 118, shelf + 14), fill=(86, 52, 30, 255))


def _fog(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    chance = random.Random(DUST_SEED)
    for _ in range(46):
        x, y = chance.randint(-80, width // 2), chance.randint(height - 190, height + 20)
        radius = chance.randint(40, 100)
        box = (x - radius, y - radius / 2, x + radius, y + radius / 2)
        draw.ellipse(box, fill=(200, 210, 230, 38))


def _ship_rail(draw: ImageDraw.ImageDraw, width: int, height: int) -> None:
    wood, brass = (92, 56, 32, 255), (170, 130, 66, 255)
    for x in range(20, 250, 56):
        draw.rounded_rectangle((x, height - 250, x + 14, height), radius=6, fill=brass)
    draw.rounded_rectangle((-20, height - 272, 262, height - 240), radius=14, fill=wood)


_CUES = {"curtain": _curtain, "bookshelf": _bookshelf, "fog": _fog, "ship_rail": _ship_rail}
