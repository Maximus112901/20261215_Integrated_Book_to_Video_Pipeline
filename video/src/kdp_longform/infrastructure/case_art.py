"""The code-drawn art of a case (ADR 0016): backdrops, panel frames, the recurring character's
silhouette. The same inputs always give the same picture."""

import random

import numpy as np
from PIL import Image, ImageDraw, ImageFilter

from kdp_longform.application.case_theme import Palette, mix
from kdp_longform.domain.settings import Rect
from kdp_longform.infrastructure.prop_shapes import HANGING, PROPS, SKY

SCALE = 2  # shapes are drawn at twice the size and scaled down, so their edges are smooth
OUTLINE = (20, 16, 28, 255)


def rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


def _gradient(size: tuple[int, int], top: str, bottom: str) -> Image.Image:
    width, height = size
    share = np.linspace(0, 1, height)[:, None, None]
    colours = np.array(rgb(top)) * (1 - share) + np.array(rgb(bottom)) * share
    return Image.fromarray(np.repeat(colours, width, axis=1).astype(np.uint8)).convert("RGBA")


def draw_prop(
    layer: Image.Image, name: str, box: Rect, tones: dict[str, tuple[int, ...]], mirror=False
) -> None:
    """One prop scaled from its 100 x 100 box into `box`. An unknown name draws nothing."""
    draw = ImageDraw.Draw(layer, "RGBA")
    unit_x, unit_y = box.w / 100, box.h / 100

    def at(points):
        found = []
        for i in range(0, len(points), 2):
            x = 100 - points[i] if mirror else points[i]
            found.append((box.x + x * unit_x, box.y + points[i + 1] * unit_y))
        return found

    for kind, points, tone, *extra in PROPS.get(name, ()):
        colour = tones[tone]
        if kind == "p":
            draw.polygon(at(points), fill=colour)
        elif kind == "l":
            width = max(1, round(extra[0] * unit_x))
            draw.line(at(points), fill=colour, width=width, joint="curve")
        else:
            first, second = at(points)
            corners = (min(first[0], second[0]), first[1], max(first[0], second[0]), second[1])
            if kind == "r":
                draw.rectangle(corners, fill=colour)
            elif kind == "e":
                draw.ellipse(corners, fill=colour)
            else:
                start, end, width = extra
                if mirror:
                    start, end = 180 - end, 180 - start
                draw.arc(corners, start, end, fill=colour, width=max(1, round(width * unit_x)))


def backdrop(
    size: tuple[int, int], palette: Palette, props: tuple[str, ...], seed: str, *, mist: bool
) -> Image.Image:
    """A wall and a floor in the palette, with up to three props of the place."""
    width, height = size[0] * SCALE, size[1] * SCALE
    chance = random.Random(seed)
    canvas = _gradient((width, height), palette.base, mix(palette.mid, palette.accent, 0.08))
    floor_y = round(height * 0.80)
    draw = ImageDraw.Draw(canvas, "RGBA")
    draw.rectangle(
        (0, floor_y, width, height), fill=(*rgb(mix(palette.base, "#000000", 0.25)), 255)
    )
    draw.line((0, floor_y, width, floor_y), fill=(*rgb(palette.mid), 255), width=6 * SCALE)
    _glow(canvas, (round(width * chance.uniform(0.3, 0.7)), round(height * 0.18)), palette.accent)
    silhouette = (*rgb(mix(palette.base, "#000000", 0.15)), 255)
    tones = {
        "s": silhouette,
        "d": (*rgb(mix(palette.base, palette.mid, 0.55)), 255),
        "h": (*rgb(mix(palette.accent, palette.mid, 0.15)), 235),
    }
    # The first prop is the one the puzzle title names, so it is the largest and nearly central.
    slots = ((0.36, 0.60), (0.04, 0.42), (0.70, 0.46))
    if chance.random() < 0.5:
        slots = ((0.34, 0.60), (0.68, 0.42), (0.02, 0.46))
    for index, name in enumerate(props[:3]):
        left, tall = slots[index]
        side = height * tall
        x = width * left + chance.uniform(-0.02, 0.02) * width
        if name in HANGING:
            box = Rect(0, 0, width, floor_y) if name == "curtain" else Rect(x, 0, side, side)
        elif name in SKY:
            box = Rect(x, height * 0.06, side, side)
        else:
            box = Rect(x, floor_y + height * 0.04 - side, side, side)
        draw_prop(canvas, name, box, tones, mirror=index == 2)
    if mist:
        _mist(canvas, chance)
    _vignette(canvas)
    return canvas.convert("RGB").resize(size, Image.Resampling.LANCZOS)


def _glow(canvas: Image.Image, centre: tuple[int, int], colour: str) -> None:
    mask = Image.new("L", canvas.size, 0)
    radius = canvas.height * 0.34
    ImageDraw.Draw(mask).ellipse(
        (centre[0] - radius, centre[1] - radius, centre[0] + radius, centre[1] + radius), fill=70
    )
    mask = mask.filter(ImageFilter.GaussianBlur(radius * 0.45))
    canvas.paste(Image.new("RGBA", canvas.size, (*rgb(colour), 255)), (0, 0), mask)


def _mist(canvas: Image.Image, chance: random.Random) -> None:
    layer = Image.new("RGBA", canvas.size)
    draw = ImageDraw.Draw(layer)
    for _ in range(40):
        x = chance.randint(-200, canvas.width)
        y = chance.randint(round(canvas.height * 0.82), canvas.height)
        radius = chance.randint(120, 360)
        draw.ellipse(
            (x - radius, y - radius / 3, x + radius, y + radius / 3), fill=(214, 224, 240, 20)
        )
    canvas.alpha_composite(layer.filter(ImageFilter.GaussianBlur(36)))


def _vignette(canvas: Image.Image) -> None:
    mask = Image.new("L", canvas.size, 150)
    width, height = canvas.size
    ImageDraw.Draw(mask).ellipse((-width * 0.1, -height * 0.2, width * 1.1, height * 1.2), fill=0)
    mask = mask.filter(ImageFilter.GaussianBlur(height * 0.12))
    canvas.paste(Image.new("RGBA", canvas.size, (0, 0, 0, 255)), (0, 0), mask)


def dim_blurred(picture: Image.Image, dim: float, blur_px: float) -> Image.Image:
    """The backdrop as mood behind the puzzle panels: soft and dark."""
    soft = picture.filter(ImageFilter.GaussianBlur(blur_px)) if blur_px else picture
    return soft.point(lambda value: round(value * dim))


def ghost_dog(side: int = 600) -> Image.Image:
    """A soft glowing silhouette of a small sitting dog, until a drawn one is supplied."""
    size = side * SCALE
    unit = size / 100
    shape = Image.new("L", (size, size), 0)
    draw = ImageDraw.Draw(shape)
    for box in ((30, 46, 66, 88), (46, 20, 78, 50), (66, 32, 90, 46), (22, 70, 52, 90)):
        draw.ellipse([value * unit for value in box], fill=255)
    for points in (
        (50, 28, 44, 6, 62, 22),  # ear
        (68, 22, 78, 6, 80, 30),
        (50, 56, 70, 40, 70, 88, 56, 88),  # chest
        (34, 82, 8, 74, 20, 66, 38, 74),  # tail
    ):
        draw.polygon([value * unit for value in points], fill=255)
    draw.rounded_rectangle((60 * unit, 66 * unit, 68 * unit, 90 * unit), radius=4 * unit, fill=255)
    glow = shape.filter(ImageFilter.GaussianBlur(5 * unit))
    dog = Image.new("RGBA", (size, size), (190, 235, 255, 0))
    dog.putalpha(glow.point(lambda value: round(value * 0.55)))
    body = Image.new("RGBA", (size, size), (236, 248, 255, 255))
    body.putalpha(shape.filter(ImageFilter.GaussianBlur(unit)).point(lambda v: round(v * 0.78)))
    dog.alpha_composite(body)
    face = ImageDraw.Draw(dog)
    for box in ((61, 30, 65, 35), (72, 30, 76, 35), (85, 36, 90, 41)):
        face.ellipse([value * unit for value in box], fill=(36, 52, 78, 230))
    return dog.resize((side, side), Image.Resampling.LANCZOS)


# ----- panel frames ----------------------------------------------------------------------------


def draw_frame(image: Image.Image, panel: Rect, style: str, accent: str) -> None:
    """A thin motif on the edge of the right-hand panel. It stays within 14 px of the edge, so it
    never sits behind text."""
    draw = ImageDraw.Draw(image)
    left, top, right, bottom = (
        round(panel.x),
        round(panel.y),
        round(panel.right),
        round(panel.bottom),
    )
    colour = rgb(accent)
    if style == "curtain":
        red, shade = (150, 28, 48), (104, 14, 34)
        for x in range(left, right, 40):
            draw.pieslice((x, top - 18, x + 40, top + 10), 0, 180, fill=red)
        draw.rectangle((left - 6, top - 10, right + 6, top - 4), fill=colour)
        for x in (left - 4, right - 6):
            for offset in range(0, 10, 4):
                draw.line(
                    (x + offset, top, x + offset, bottom),
                    fill=red if offset % 8 else shade,
                    width=4,
                )
    elif style == "wood":
        for x in (left - 6, right - 6):
            draw.rectangle((x, top, x + 12, bottom), fill=(112, 74, 44))
            for y in range(top + 30, bottom, 90):
                draw.line((x + 4, y, x + 4, y + 46), fill=(74, 46, 28), width=2)
                draw.line((x + 8, y + 40, x + 8, y + 70), fill=(150, 104, 64), width=2)
        draw.rectangle((left - 6, bottom - 4, right + 6, bottom + 8), fill=(112, 74, 44))
    elif style == "rope":
        tan, dark = (205, 172, 118), (128, 100, 62)
        draw.rounded_rectangle(
            (left - 3, top - 3, right + 3, bottom + 3), radius=20, outline=tan, width=8
        )
        for x in range(left + 20, right - 20, 14):
            for y in (top - 3, bottom - 4):
                draw.line((x, y, x + 7, y + 7), fill=dark, width=2)
        for y in range(top + 20, bottom - 20, 14):
            for x in (left - 3, right - 4):
                draw.line((x, y, x + 7, y + 7), fill=dark, width=2)
    elif style == "brass":
        draw.rounded_rectangle((left, top, right, bottom), radius=18, outline=colour, width=2)
        for x, dx in ((left - 6, 1), (right + 6, -1)):
            for y, dy in ((top - 6, 1), (bottom + 6, -1)):
                draw.line((x, y, x + 56 * dx, y), fill=colour, width=8)
                draw.line((x, y, x, y + 56 * dy), fill=colour, width=8)
                draw.ellipse(
                    (x + 6 * dx - 4, y + 6 * dy - 4, x + 6 * dx + 4, y + 6 * dy + 4), fill=colour
                )
    elif style == "bunting":
        flags = ((235, 78, 92), (255, 211, 92), (96, 190, 214))
        draw.line((left, top - 8, right, top - 8), fill=colour, width=2)
        for i, x in enumerate(range(left + 4, right - 24, 34)):
            draw.polygon((x, top - 8, x + 24, top - 8, x + 12, top + 10), fill=flags[i % 3])
