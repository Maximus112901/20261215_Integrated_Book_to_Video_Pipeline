"""A map pin for a place name, drawn in code (this project's own work)."""

from PIL import Image, ImageDraw

SCALE = 4


def place_pin(side: int) -> Image.Image:
    """The pin as an `L` mask, `side` pixels square."""
    unit = side * SCALE / 100
    mask = Image.new("L", (side * SCALE,) * 2, 0)
    draw = ImageDraw.Draw(mask)
    draw.ellipse((22 * unit, 6 * unit, 78 * unit, 62 * unit), fill=255)
    draw.polygon([(26 * unit, 46 * unit), (74 * unit, 46 * unit), (50 * unit, 94 * unit)], fill=255)
    draw.ellipse((39 * unit, 23 * unit, 61 * unit, 45 * unit), fill=0)
    return mask.resize((side, side), Image.Resampling.LANCZOS)
