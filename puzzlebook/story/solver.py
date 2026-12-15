"""The facts a mystery's clues are written in, and a plain-Python solver (ADR 0019, item 3).

The model gives each clue as a fact in this small closed grammar; a pack's template renders the
sentence, so the printed text cannot disagree with the logic. A mystery is accepted only when its
facts leave exactly one culprit, place and item. Ported from the spike in tests/story_spike.py.
"""

from dataclasses import dataclass
from itertools import permutations

# Kind -> which board lists its names come from, in order. The kinds are fixed: a new one changes
# what every pack must template, so it is a change to this module and to the packs together.
FACT_SLOTS = {
    "at": ("suspect", "place"),  # a suspect was in a place
    "not_at": ("suspect", "place"),
    "carried": ("suspect", "item"),  # a suspect carried an item
    "not_carried": ("suspect", "item"),
    "not_scene": ("place",),  # nothing happened in this place
    "not_weapon": ("item",),  # this item was not the weapon
    "not_culprit": ("suspect",),  # this suspect is innocent
}
FACT_ARITY = {kind: len(slots) for kind, slots in FACT_SLOTS.items()}

Fact = tuple[str, ...]
Answer = tuple[str, str, str]


@dataclass(frozen=True)
class Mystery:
    suspects: list[str]
    places: list[str]
    items: list[str]


def fact_problem(mystery: Mystery, fact: Fact) -> str | None:
    """Why this fact cannot be used on this board, or None."""
    kind, names = fact[0], fact[1:]
    if kind not in FACT_ARITY:
        return f"unknown fact kind {kind!r}"
    if len(names) != FACT_ARITY[kind]:
        return f"fact {kind!r} takes {FACT_ARITY[kind]} name(s), got {len(names)}"
    lists = {"suspect": mystery.suspects, "place": mystery.places, "item": mystery.items}
    for name, slot in zip(names, FACT_SLOTS[kind], strict=True):
        if name not in lists[slot]:
            return f"fact {kind!r} names {name!r}, which is not on the board in that slot"
    return None


class Board:
    """The culprit is whoever was at the scene holding the weapon, so the place and item
    assignments are independent, and an answer is any (suspect, place, item) still possible."""

    def __init__(self, mystery: Mystery):
        self.mystery = mystery
        self.place_perms = list(permutations(mystery.places))
        self.item_perms = list(permutations(mystery.items))
        self.banned_suspects: set[str] = set()
        self.banned_places: set[str] = set()
        self.banned_items: set[str] = set()

    def add(self, fact: Fact) -> None:
        problem = fact_problem(self.mystery, fact)
        if problem:
            raise ValueError(problem)
        kind, subject = fact[0], fact[1]
        if kind in ("at", "not_at"):
            position = self.mystery.suspects.index(subject)
            self.place_perms = [
                perm for perm in self.place_perms if (perm[position] == fact[2]) == (kind == "at")
            ]
        elif kind in ("carried", "not_carried"):
            position = self.mystery.suspects.index(subject)
            self.item_perms = [
                perm
                for perm in self.item_perms
                if (perm[position] == fact[2]) == (kind == "carried")
            ]
        elif kind == "not_scene":
            self.banned_places.add(subject)
        elif kind == "not_weapon":
            self.banned_items.add(subject)
        else:
            self.banned_suspects.add(subject)

    def answers(self) -> set[Answer]:
        found: set[Answer] = set()
        for position, suspect in enumerate(self.mystery.suspects):
            if suspect in self.banned_suspects:
                continue
            places = {perm[position] for perm in self.place_perms} - self.banned_places
            items = {perm[position] for perm in self.item_perms} - self.banned_items
            found |= {(suspect, place, item) for place in places for item in items}
        return found


def solve(mystery: Mystery, facts: list[Fact]) -> set[Answer]:
    board = Board(mystery)
    for fact in facts:
        board.add(fact)
    return board.answers()
