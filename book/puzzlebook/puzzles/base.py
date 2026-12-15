"""Puzzle plugin contract and registry (ARCHITECTURE section 4).

Plugins never see prompts, replies, print sizes or config files: the pipeline hands them content,
a seeded RNG and a box to draw in.
"""

from dataclasses import dataclass
from random import Random
from typing import Any, Literal, Protocol

from pydantic import BaseModel

# The renderer registers the embedded TTFs under these names, so plugins stay unaware of files.
BODY_FONT = "Body"
BOLD_FONT = "Body-Bold"


@dataclass(frozen=True)
class Rect:
    """A box in PDF points; (x, y) is the bottom-left corner."""

    x: float
    y: float
    width: float
    height: float


@dataclass(frozen=True)
class ContentSpec:
    kind: Literal["words", "word_clue", "case"]
    per_puzzle: int
    min_len: int
    max_len: int


class Puzzle(BaseModel):
    type_id: str
    seed: int
    params: dict[str, Any]
    data: dict[str, Any]


class PuzzleType(Protocol):
    id: str
    name: str
    content_spec: ContentSpec | None
    params_model: type[BaseModel]
    puzzles_per_page: int
    solutions_per_page: int

    def generate(self, params: BaseModel, content: list | None, rng: Random) -> Puzzle: ...

    def render(self, puzzle: Puzzle, canvas, box: Rect, solution: bool) -> None: ...


REGISTRY: dict[str, PuzzleType] = {}


def register(puzzle_type: PuzzleType) -> PuzzleType:
    if puzzle_type.id in REGISTRY:
        raise ValueError(f"Puzzle type {puzzle_type.id!r} is already registered")
    REGISTRY[puzzle_type.id] = puzzle_type
    return puzzle_type
