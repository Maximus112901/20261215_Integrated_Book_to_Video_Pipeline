"""Story layer logic with no database: packs, the clue solver, final-puzzle boxes (ADR 0019)."""

from puzzlebook.story.finale import assign_boxes, phrase_letters, stuck_letters
from puzzlebook.story.pack import (
    NO_PROP,
    LoadedPack,
    NarrativeRules,
    StoryPack,
    load_pack,
    render_clue,
)
from puzzlebook.story.solver import FACT_ARITY, FACT_SLOTS, Fact, Mystery, fact_problem, solve

__all__ = [
    "FACT_ARITY",
    "FACT_SLOTS",
    "Fact",
    "NO_PROP",
    "LoadedPack",
    "Mystery",
    "NarrativeRules",
    "StoryPack",
    "assign_boxes",
    "fact_problem",
    "load_pack",
    "phrase_letters",
    "render_clue",
    "solve",
    "stuck_letters",
]
