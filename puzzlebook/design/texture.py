"""Seeded cover texture for the story template: fine grain and a faded letter grid.

Everything is plain vector shapes and solid colours, mixed here. No SVG filter and no alpha:
Chromium turns filters into a raster when it prints, and that would raise the 300 DPI question
(ADR 0015). Coordinates are points from the top left of the box, the way SVG counts them.
"""

import math
from random import Random

GRAIN_SPECK_PT = 1.0  # at least the 0.75 pt line width KDP's guide gives, so no speck is a hairline
GRAIN_PER_TONE = 5000
GRID_CELL_PT = 22.0
GRID_FONT_PT = 16.0  # well above the 7 pt print minimum
GRID_CENTRE_STRENGTH = 0.14
GRID_EDGE_STRENGTH = 0.04
LETTERS = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"


def mix_colour(first: str, second: str, fraction: float) -> str:
    """Blend two #RRGGBB colours; fraction 0 gives the first, 1 the second."""
    if not 0 <= fraction <= 1:
        raise ValueError(f"fraction must be between 0 and 1, got {fraction}")
    first_channels = [int(first[index : index + 2], 16) for index in (1, 3, 5)]
    second_channels = [int(second[index : index + 2], 16) for index in (1, 3, 5)]
    mixed = [
        round(low + (high - low) * fraction)
        for low, high in zip(first_channels, second_channels, strict=True)
    ]
    return "#{:02X}{:02X}{:02X}".format(*mixed)


def grain_paths(
    seed: int, width: float, height: float, light: str, dark: str
) -> list[dict[str, str]]:
    """Two paths of tiny squares, one lighter and one darker than the background."""
    rng = Random(seed)
    size = GRAIN_SPECK_PT
    paths = []
    for colour in (light, dark):
        squares = []
        for _ in range(GRAIN_PER_TONE):
            x = rng.uniform(0, width - size)
            y = rng.uniform(0, height - size)
            squares.append(f"M{x:.2f} {y:.2f}h{size:g}v{size:g}h-{size:g}z")
        paths.append({"d": "".join(squares), "colour": colour})
    return paths


def letter_grid(
    seed: int, left: float, top: float, width: float, height: float, background: str, text: str
) -> list[dict]:
    """Letters in cells that fade from the middle of the box to its edge, as solid colours."""
    rng = Random(seed)
    columns = max(1, int(width // GRID_CELL_PT))
    rows = max(1, int(height // GRID_CELL_PT))
    offset_x = left + (width - columns * GRID_CELL_PT) / 2
    offset_y = top + (height - rows * GRID_CELL_PT) / 2
    cells = []
    for row in range(rows):
        for column in range(columns):
            # Distance from the centre in box fractions, so a wide box fades evenly both ways.
            across = (column + 0.5) / columns * 2 - 1
            down = (row + 0.5) / rows * 2 - 1
            distance = min(1.0, math.hypot(across, down) / math.sqrt(2))
            strength = GRID_CENTRE_STRENGTH + (GRID_EDGE_STRENGTH - GRID_CENTRE_STRENGTH) * distance
            cells.append(
                {
                    "x": f"{offset_x + (column + 0.5) * GRID_CELL_PT:.2f}",
                    "y": f"{offset_y + (row + 0.5) * GRID_CELL_PT + GRID_FONT_PT * 0.35:.2f}",
                    "letter": rng.choice(LETTERS),
                    "colour": mix_colour(background, text, strength),
                }
            )
    return cells
