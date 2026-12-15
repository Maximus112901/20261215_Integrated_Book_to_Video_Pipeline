"""Code-drawn text-art ornaments (FR-41 theme graphic).

Made by code from the book seed, so the provenance is "algorithm" and they never touch the AI
disclosure. Chatbot-made art would need the llm.py door and an ADR (ROADMAP, after M1).
"""

from dataclasses import dataclass
from random import Random

# Plain ASCII only: every glyph is in the embedded font, and nothing reads as a picture
# borrowed from elsewhere.
MOTIFS = ("-=", "~-", "*-", "+-", "o-", "-")
CENTERS = ("*", "+", "o", "#", "<>")
FILLS = ("*", "+", "o", "#")
CELL_WIDTH_RATIO = 0.75  # cell width as a share of the font size
ROW_HEIGHT_RATIO = CELL_WIDTH_RATIO  # square cells, so shapes keep their proportions


@dataclass(frozen=True)
class Ornaments:
    """One book's ornaments, chosen once so every page of a book matches."""

    motif: str
    center: str
    fill: str


def pick_ornaments(rng: Random) -> Ornaments:
    return Ornaments(rng.choice(MOTIFS), rng.choice(CENTERS), rng.choice(FILLS))


def divider(ornaments: Ornaments, cells: int) -> list[str]:
    """One mirrored row, e.g. "-=-=- * -=-=-". Odd-width so the centre sits in the middle."""
    if cells < len(ornaments.center) + 4:
        raise ValueError(f"A divider needs at least {len(ornaments.center) + 4} cells")
    side = (cells - len(ornaments.center) - 2) // 2
    left = (ornaments.motif * side)[:side]
    return [f"{left} {ornaments.center} {left[::-1]}"]


def diamond(ornaments: Ornaments, radius: int) -> list[str]:
    """An outlined diamond, 2 * radius + 1 cells square."""
    if radius < 1:
        raise ValueError("A diamond needs a radius of at least 1")
    size = 2 * radius + 1
    rows = []
    for row in range(size):
        offset = abs(radius - row)
        line = [" "] * size
        line[offset] = line[size - 1 - offset] = ornaments.fill
        rows.append("".join(line))
    return rows


def cells_across(width_pt: float, size_pt: float) -> int:
    return int(width_pt // (size_pt * CELL_WIDTH_RATIO))


def draw_text_art(canvas, rows: list[str], center_x: float, top_y: float, font, size_pt) -> float:
    """Draw each character centred in its own cell, so any font keeps the art aligned.

    Returns the y below the last row.
    """
    cell = size_pt * CELL_WIDTH_RATIO
    canvas.setFont(font, size_pt)
    y = top_y
    for row in rows:
        y -= size_pt * ROW_HEIGHT_RATIO
        left = center_x - len(row) * cell / 2
        for index, char in enumerate(row):
            if char != " ":
                canvas.drawCentredString(left + (index + 0.5) * cell, y, char)
    return y
