"""Importing this package registers every puzzle type (ADR-2)."""

from puzzlebook.puzzles import (
    casefile,  # noqa: F401  (import registers the plugin)
    timeline,  # noqa: F401  (import registers the plugin)
    wordsearch,  # noqa: F401  (import registers the plugin)
)
from puzzlebook.puzzles.base import REGISTRY, ContentSpec, Puzzle, PuzzleType, Rect, register

__all__ = ["REGISTRY", "ContentSpec", "Puzzle", "PuzzleType", "Rect", "register"]
