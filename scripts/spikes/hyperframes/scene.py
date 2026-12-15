"""Trial scene shared by the HyperFrames page, the Pillow render and the frame checks.

Pure data and math: synthetic puzzle, layout, timeline and camera. Standard library only.
"""

import math
import os
import random
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TRIAL = ROOT / "work" / os.environ.get("HF_TRIAL", "spike_hyperframes")
PROJECT = TRIAL / "project"
RENDERS = TRIAL / "renders"
ASSETS = PROJECT / "assets"

WIDTH, HEIGHT = 1920, 1080
FPS = 30
DURATION = 30
FRAMES = FPS * DURATION

STAGE_X, STAGE_Y, STAGE = 96, 72, 888
GRID_CELLS = 15
GRID_MARGIN = 52
CELL = (STAGE - 2 * GRID_MARGIN) / GRID_CELLS
LETTER_SIZE = 34
HIGHLIGHT_WIDTH = 0.72 * CELL
# A dot on a cell corner and one ordinary letter, both away from every highlight, track motion.
DOT_CORNER = (5, 10)
DOT_RADIUS = 6
TRACKED_LETTER = (12, 3)

PANEL_X, PANEL_RIGHT = 1056, 1800
BAR_Y, BAR_HEIGHT = 780, 28

BACKGROUND = (24, 28, 46)
PAPER = (246, 240, 228)
INK = (30, 30, 34)
CREAM = (240, 232, 214)
HIGHLIGHT = (255, 208, 64)
ACCENT = (232, 96, 72)

BUMPER_HOLD_END = 2.0
BUMPER_END = 2.6
TIMER_START, TIMER_END = 3.0, 27.0
SWEEP_SECONDS = 1.5
SOUND_STARTS = (2.0, 11.5, 17.5, 23.5)
SOUND_SECONDS = 0.6

BOOK_TITLE = "Sample Synthetic Puzzle Book"


@dataclass(frozen=True)
class Placement:
    word: str
    row: int
    column: int
    row_step: int
    column_step: int
    sweep_start: float | None = None

    def cells(self) -> list[tuple[int, int]]:
        return [
            (self.row + i * self.row_step, self.column + i * self.column_step)
            for i in range(len(self.word))
        ]


# Three revealed words in three directions: rightward, diagonal down-right, upward.
PLACEMENTS = (
    Placement("LANTERN", 1, 2, 0, 1, sweep_start=10.0),
    Placement("COMPASS", 4, 3, 1, 1, sweep_start=16.0),
    Placement("HARBOUR", 11, 13, -1, 0, sweep_start=22.0),
    Placement("ANCHOR", 3, 0, 1, 0),
    Placement("VOYAGE", 13, 6, 0, 1),
    Placement("BEACON", 3, 8, 0, 1),
    Placement("TIDE", 7, 1, 1, 0),
    Placement("SAIL", 6, 11, 1, 0),
)
REVEALED = tuple(placement for placement in PLACEMENTS if placement.sweep_start is not None)


def build_grid() -> list[str]:
    generator = random.Random(20261129)
    grid: list[list[str | None]] = [[None] * GRID_CELLS for _ in range(GRID_CELLS)]
    for placement in PLACEMENTS:
        for letter, (row, column) in zip(placement.word, placement.cells(), strict=True):
            if grid[row][column] not in (None, letter):
                raise ValueError(f"{placement.word} collides at {row},{column}")
            grid[row][column] = letter
    return [
        "".join(letter or generator.choice("ABCDEFGHIJKLMNOPQRSTUVWXYZ") for letter in line)
        for line in grid
    ]


def cell_center(row: int, column: int) -> tuple[float, float]:
    return (GRID_MARGIN + (column + 0.5) * CELL, GRID_MARGIN + (row + 0.5) * CELL)


def dot_center() -> tuple[float, float]:
    row, column = DOT_CORNER
    return (GRID_MARGIN + column * CELL, GRID_MARGIN + row * CELL)


def camera_at(time_s: float) -> tuple[float, float, float]:
    """Return (left, top, zoom): the visible square of the stage in stage pixels."""
    zoom = 1.04 + 0.04 * time_s / DURATION
    center_x = STAGE / 2 + 14 * math.sin(2 * math.pi * time_s / 24)
    center_y = STAGE / 2 + 10 * math.sin(2 * math.pi * time_s / 31 + 1)
    size = STAGE / zoom
    left = min(max(center_x - size / 2, 0.0), STAGE - size)
    top = min(max(center_y - size / 2, 0.0), STAGE - size)
    return (left, top, zoom)


def to_screen(point: tuple[float, float], time_s: float) -> tuple[float, float]:
    left, top, zoom = camera_at(time_s)
    return (STAGE_X + (point[0] - left) * zoom, STAGE_Y + (point[1] - top) * zoom)


def sweep_progress(placement: Placement, time_s: float) -> float | None:
    if placement.sweep_start is None or time_s < placement.sweep_start:
        return None
    return min((time_s - placement.sweep_start) / SWEEP_SECONDS, 1.0)


def timer_fraction(time_s: float) -> float:
    return min(max((TIMER_END - time_s) / (TIMER_END - TIMER_START), 0.0), 1.0)


def timer_text(time_s: float) -> str:
    seconds = math.ceil(timer_fraction(time_s) * (TIMER_END - TIMER_START) - 1e-6)
    return f"00:{seconds:02d}"


def found_count(time_s: float) -> int:
    return sum(1 for placement in REVEALED if (sweep_progress(placement, time_s) or 0) >= 1.0)


def bumper_offset(time_s: float) -> float:
    """Vertical offset of the bumper panel: 0 while it holds, -HEIGHT once gone."""
    progress = min(max((time_s - BUMPER_HOLD_END) / (BUMPER_END - BUMPER_HOLD_END), 0.0), 1.0)
    # GSAP's power2.inOut, which the HyperFrames page uses.
    eased = 4 * progress**3 if progress < 0.5 else 1 - (-2 * progress + 2) ** 3 / 2
    return -HEIGHT * eased
