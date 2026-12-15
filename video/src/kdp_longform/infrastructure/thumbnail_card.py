"""The grid card: the letters of the crop, a hand-drawn marker loop round the word and a
magnifying glass over its middle. Only the circled cells are dark (reveals are exact)."""

import math
import random
from dataclasses import dataclass

from PIL import Image, ImageDraw

from kdp_longform.application.release_settings import ThumbnailSettings
from kdp_longform.application.thumbnail_grid import GridCrop
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.thumbnail_paint import rgb

MARGIN_PX = 140  # clear space round the card for the loop and the handle of the glass
HANDLE_PX = 120
WOBBLE_SEED = 7
LOOP_STROKES = ((0, 0, 11), (6, -5, 6))  # offset x, offset y, width: two passes of a marker


@dataclass(frozen=True)
class Card:
    image: Image.Image
    word_cells: tuple[tuple[float, float], ...]  # centres of the circled cells, in card pixels


def draw_card(crop: GridCrop, settings: ThumbnailSettings, fonts: FontRegistry) -> Card:
    cell, pad = settings.cell_px, settings.card_padding_px
    rows, cols = len(crop.letters), len(crop.letters[0])
    panel = (cols * cell + 2 * pad, rows * cell + 2 * pad)
    image = Image.new("RGBA", (panel[0] + 2 * MARGIN_PX, panel[1] + 2 * MARGIN_PX))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle(
        (MARGIN_PX, MARGIN_PX, MARGIN_PX + panel[0], MARGIN_PX + panel[1]),
        radius=26,
        fill=rgb(settings.card_colour),
        outline=rgb(settings.outline_colour),
        width=8,
    )

    def centre(row: int, col: int) -> tuple[float, float]:
        return (MARGIN_PX + pad + (col + 0.5) * cell, MARGIN_PX + pad + (row + 0.5) * cell)

    font = fonts.load(settings.font, settings.letter_size_px)
    circled = set(crop.circled)
    for row, letters in enumerate(crop.letters):
        for col, letter in enumerate(letters):
            ink = settings.ink_colour if (row, col) in circled else settings.faded_colour
            draw.text(centre(row, col), letter, font=font, fill=rgb(ink), anchor="mm")
    word = tuple(centre(row, col) for row, col in crop.circled)
    _loop(draw, word, settings)
    _glass(image, word, settings)
    return Card(image, word)


def _loop(draw: ImageDraw.ImageDraw, word, settings: ThumbnailSettings) -> None:
    """An ellipse along the word's own angle, so a diagonal word is circled too."""
    start, end = word[0], word[-1]
    angle = math.atan2(end[1] - start[1], end[0] - start[0])
    middle = ((start[0] + end[0]) / 2, (start[1] + end[1]) / 2)
    long_radius = math.dist(start, end) / 2 + settings.cell_px / 2 + 16
    short_radius = settings.cell_px / 2 + 10
    chance = random.Random(WOBBLE_SEED)
    for offset_x, offset_y, width in LOOP_STROKES:
        points = []
        for degrees in range(0, 361, 4):
            turn = math.radians(degrees + 200)
            along = (long_radius + (6 if 330 < degrees < 360 else 0)) * math.cos(turn)
            across = short_radius * math.sin(turn)
            x = middle[0] + along * math.cos(angle) - across * math.sin(angle)
            y = middle[1] + along * math.sin(angle) + across * math.cos(angle)
            points.append(
                (
                    x + offset_x + chance.uniform(-1.5, 1.5),
                    y + offset_y + chance.uniform(-1.5, 1.5),
                )
            )
        draw.line(points, fill=rgb(settings.marker_colour), width=width, joint="curve")


def _glass(image: Image.Image, word, settings: ThumbnailSettings) -> None:
    """Over the middle letter. The radius is chosen so the rim falls between two letters."""
    lens_x, lens_y = word[(len(word) - 1) // 2]
    step_x, step_y = (word[1][0] - word[0][0], word[1][1] - word[0][1]) if len(word) > 1 else (1, 0)
    diagonal = bool(step_x and step_y)
    cells = settings.lens_radius_cells_diagonal if diagonal else settings.lens_radius_cells
    radius = round(cells * settings.cell_px)
    source = round(radius / settings.lens_zoom)
    zoomed = image.crop(
        (int(lens_x - source), int(lens_y - source), int(lens_x + source), int(lens_y + source))
    ).resize((2 * radius, 2 * radius), Image.Resampling.LANCZOS)
    mask = Image.new("L", zoomed.size, 0)
    ImageDraw.Draw(mask).ellipse((0, 0, 2 * radius - 1, 2 * radius - 1), fill=255)

    draw = ImageDraw.Draw(image)
    # The handle points down and right, or down and left when the word itself runs that way.
    side = -1 if diagonal and step_x * step_y > 0 else 1
    grip = (lens_x + side * radius * 0.72, lens_y + radius * 0.72)
    tip = (grip[0] + side * HANDLE_PX, grip[1] + HANDLE_PX)
    draw.line((grip, tip), fill=rgb(settings.outline_colour), width=34)
    draw.line((grip, tip), fill=rgb(settings.handle_colour), width=22)
    image.paste(zoomed, (int(lens_x - radius), int(lens_y - radius)), mask)
    for extra, colour, width in ((12, settings.outline_colour, 10), (6, settings.rim_colour, 8)):
        reach = radius + extra
        draw.ellipse(
            (lens_x - reach, lens_y - reach, lens_x + reach, lens_y + reach),
            outline=rgb(colour),
            width=width,
        )
