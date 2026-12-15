"""Story layer logic with no database: packs, the clue solver, final-puzzle boxes (ADR 0019)."""

from pack_contract.mystery_solver import BASE_FACT_SLOTS as FACT_SLOTS
from pack_contract.mystery_solver import FACT_SLOTS as RICH_FACT_SLOTS
from pack_contract.mystery_solver import Answer, Fact, fact_problem, solve
from pack_contract.mystery_solver import Board as Mystery

from puzzlebook.story.finale import assign_boxes, phrase_letters, stuck_letters
from puzzlebook.story.pack import (
    NO_PROP,
    LoadedPack,
    NarrativeRules,
    StoryPack,
    load_pack,
    render_clue,
)

# The book writes the base kinds until its packs carry the richer ones (ADR 0009).
FACT_ARITY = {kind: len(slots) for kind, slots in FACT_SLOTS.items()}

__all__ = [
    "Answer",
    "FACT_ARITY",
    "FACT_SLOTS",
    "RICH_FACT_SLOTS",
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
