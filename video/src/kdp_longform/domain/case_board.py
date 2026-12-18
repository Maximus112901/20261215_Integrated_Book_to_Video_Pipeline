"""What the case board shows: the names, the clue sentences and the names a clue crosses out.

It shows only what a clue states and deduces nothing (ADR 0009, item 8).
"""

from collections.abc import Sequence
from dataclasses import dataclass

from pack_contract.story import CROSS_OUT_SLOTS, RICH_FACT_SLOTS, ClueFact


@dataclass(frozen=True)
class BoardClue:
    sentence: str  # the pack's clue
    crossed: tuple[str, str] | None  # (slot, name) that this clue rules out
    not_carried: tuple[str, str] | None = None  # (item, suspect): the suspect did not carry it


# The kinds of name that a case note has a card for. A motive, a time window and a method have none.
CARD_SLOTS = ("suspect", "place", "item")


def clue_subjects(fact: ClueFact) -> tuple[tuple[str, str], ...]:
    """(slot, name) for each name of a clue that a case note can show."""
    pairs = zip(RICH_FACT_SLOTS[fact.kind], fact.names, strict=False)
    return tuple((slot, name) for slot, name in pairs if slot in CARD_SLOTS)


def board_clues(facts: Sequence[ClueFact], sentences: Sequence[str]) -> tuple[BoardClue, ...]:
    """One entry per puzzle, in puzzle order. Facts outside the cross-out kinds are notes only."""
    clues = []
    for fact, sentence in zip(facts, sentences, strict=True):
        slot = CROSS_OUT_SLOTS.get(fact.kind)
        crossed = None if slot is None else (slot, fact.names[0])
        # The fact's names follow FACT_SLOTS: the suspect first, then the item.
        note = (fact.names[1], fact.names[0]) if fact.kind == "not_carried" else None
        clues.append(BoardClue(sentence, crossed, note))
    return tuple(clues)
