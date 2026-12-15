"""The one solver for a mystery's clues (ADR 0009).

The book and the video both import this module. A fact is a tuple: its kind, then names from the
board. A mystery is accepted only when its facts leave exactly one answer. Every possible story is
tried, which is cheap for a board of five.

The story rules: each suspect was in one place, held one item, had one motive and was free in one
time window, and no two suspects share one. Each item was used in one way. The culprit is the
suspect who was at the scene, holding the weapon. So the place, item, motive and window of the
answer all belong to the culprit, and the method belongs to the weapon.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from itertools import permutations
from typing import NamedTuple

# Kind -> the board lists its names come from, in order. A new kind changes what every story pack
# must template, so it is a change to this module and to the packs together.
BASE_FACT_SLOTS = {
    "at": ("suspect", "place"),  # a suspect was in a place
    "not_at": ("suspect", "place"),
    "carried": ("suspect", "item"),  # a suspect carried an item
    "not_carried": ("suspect", "item"),
    "not_scene": ("place",),  # nothing happened in this place
    "not_weapon": ("item",),  # this item was not the weapon
    "not_culprit": ("suspect",),  # this suspect is innocent
}
# Kinds that need the extra lists of a v2 board (ADR 0009).
EXTRA_FACT_SLOTS = {
    "motive": ("suspect", "motive"),
    "not_motive": ("suspect", "motive"),
    "in_window": ("suspect", "window"),  # a suspect was free in a time window
    "not_in_window": ("suspect", "window"),
    "method": ("item", "method"),  # an item was used in one way
    "not_method": ("item", "method"),
    "not_crime_window": ("window",),
}
FACT_SLOTS = {**BASE_FACT_SLOTS, **EXTRA_FACT_SLOTS}
FACT_ARITY = {kind: len(slots) for kind, slots in FACT_SLOTS.items()}

# A witness fact: ("witness", who, "true" or "false", inner kind, *inner names). The inner fact is
# a pair kind. A reliable witness says what is so. An unreliable one says what is not.
WITNESS = "witness"
OPPOSITE = {
    "at": "not_at",
    "not_at": "at",
    "carried": "not_carried",
    "not_carried": "carried",
    "motive": "not_motive",
    "not_motive": "motive",
    "in_window": "not_in_window",
    "not_in_window": "in_window",
    "method": "not_method",
    "not_method": "method",
}

Fact = tuple[str, ...]


class Answer(NamedTuple):
    """A suspect, place and item, plus the motive, window and method when the board has them."""

    suspect: str
    place: str
    item: str
    motive: str = ""
    window: str = ""
    method: str = ""


@dataclass(frozen=True)
class Board:
    suspects: Sequence[str]
    places: Sequence[str]
    items: Sequence[str]
    motives: Sequence[str] = ()
    windows: Sequence[str] = ()
    methods: Sequence[str] = ()

    def names(self, slot: str) -> Sequence[str]:
        return {
            "suspect": self.suspects,
            "place": self.places,
            "item": self.items,
            "motive": self.motives,
            "window": self.windows,
            "method": self.methods,
        }[slot]


def expand_fact(fact: Fact) -> Fact:
    """The plain fact that a witness fact stands for. Any other fact comes back unchanged."""
    if fact[0] != WITNESS:
        return fact
    if len(fact) < 5 or fact[2] not in ("true", "false") or fact[3] not in OPPOSITE:
        raise ValueError(
            f"a witness fact is (witness, who, true|false, pair kind, names): {fact!r}"
        )
    inner = fact[3:]
    return inner if fact[2] == "true" else (OPPOSITE[inner[0]], *inner[1:])


def fact_problem(board: Board, fact: Fact) -> str | None:
    """Why this fact cannot be used on this board, or None."""
    if fact and fact[0] == WITNESS:
        try:
            plain = expand_fact(fact)
        except ValueError as error:
            return str(error)
        if fact[1] not in board.suspects:
            return f"witness {fact[1]!r} is not a suspect on the board"
        return fact_problem(board, plain)
    kind, names = fact[0], fact[1:]
    if kind not in FACT_ARITY:
        return f"unknown fact kind {kind!r}"
    if len(names) != FACT_ARITY[kind]:
        return f"fact {kind!r} takes {FACT_ARITY[kind]} name(s), got {len(names)}"
    for name, slot in zip(names, FACT_SLOTS[kind], strict=True):
        if name not in board.names(slot):
            return f"fact {kind!r} names {name!r}, which is not on the board in that slot"
    return None


def solve(board: Board, facts: Sequence[Fact]) -> set[Answer]:
    """Every answer that fits all the facts. One answer means the mystery is fair."""
    suspects = list(board.suspects)
    suspect_perms = {
        "place": list(permutations(board.places, len(suspects))),
        "item": list(permutations(board.items, len(suspects))),
        "motive": list(permutations(board.motives, len(suspects))) if board.motives else [()],
        "window": list(permutations(board.windows, len(suspects))) if board.windows else [()],
    }
    method_perms = list(permutations(board.methods, len(board.items))) if board.methods else [()]
    banned = {"suspect": set(), "place": set(), "item": set(), "window": set()}
    for raw in facts:
        problem = fact_problem(board, raw)
        if problem:
            raise ValueError(problem)
        fact = expand_fact(raw)
        kind, names = fact[0], fact[1:]
        if kind in (
            "at",
            "not_at",
            "carried",
            "not_carried",
            "motive",
            "not_motive",
            "in_window",
            "not_in_window",
        ):
            dimension = {
                "at": "place",
                "carried": "item",
                "motive": "motive",
                "in_window": "window",
            }[kind.removeprefix("not_")]
            position = suspects.index(names[0])
            wanted = not kind.startswith("not_")
            suspect_perms[dimension] = [
                perm for perm in suspect_perms[dimension] if (perm[position] == names[1]) == wanted
            ]
        elif kind in ("method", "not_method"):
            position = list(board.items).index(names[0])
            wanted = kind == "method"
            method_perms = [perm for perm in method_perms if (perm[position] == names[1]) == wanted]
        else:
            banned[
                {
                    "not_scene": "place",
                    "not_weapon": "item",
                    "not_culprit": "suspect",
                    "not_crime_window": "window",
                }[kind]
            ].add(names[0])
    found: set[Answer] = set()
    for position, suspect in enumerate(suspects):
        if suspect in banned["suspect"]:
            continue
        places = {perm[position] for perm in suspect_perms["place"]} - banned["place"]
        items = {perm[position] for perm in suspect_perms["item"]} - banned["item"]
        motives = {perm[position] for perm in suspect_perms["motive"]} if board.motives else {""}
        windows = (
            ({perm[position] for perm in suspect_perms["window"]} - banned["window"])
            if board.windows
            else {""}
        )
        for item in items:
            methods = (
                {perm[list(board.items).index(item)] for perm in method_perms}
                if board.methods
                else {""}
            )
            found |= {
                Answer(suspect, place, item, motive, window, method)
                for place in places
                for motive in motives
                for window in windows
                for method in methods
            }
    return found


def culprits(board: Board, facts: Sequence[Fact]) -> frozenset[str]:
    """Every suspect who is the culprit in at least one story that fits all `facts`."""
    return frozenset(answer.suspect for answer in solve(board, facts))


def is_unique(board: Board, facts: Sequence[Fact]) -> bool:
    return len(solve(board, facts)) == 1


def needed_clues(board: Board, facts: Sequence[Fact], culprit: str) -> tuple[int, ...]:
    """Indices of a smallest set of clues that still gives only `culprit`, or () when all the
    clues together do not. Later clues are dropped first, so the viewer's earliest ones stay."""
    only = frozenset({culprit})
    kept = list(range(len(facts)))
    if culprits(board, facts) != only:
        return ()
    for index in reversed(range(len(facts))):
        trial = [other for other in kept if other != index]
        if culprits(board, [facts[i] for i in trial]) == only:
            kept = trial
    return tuple(kept)


def direct_clues(board: Board, facts: Sequence[Fact], culprit: str) -> tuple[int, ...]:
    """Clues that name the culprit alone: with that clue and no other, only `culprit` is left."""
    only = frozenset({culprit})
    return tuple(index for index, fact in enumerate(facts) if culprits(board, [fact]) == only)


# What a required deduction says about the answer: ("is", slot, name) or ("not", slot, name).
Deduction = tuple[str, str, str]


@dataclass(frozen=True)
class Step:
    """One deduction the reader must make, and the clues it may use."""

    deduction: Deduction
    clues: tuple[int, ...]


def _holds(answers: set[Answer], deduction: Deduction) -> bool:
    mode, slot, name = deduction
    values = {getattr(answer, slot) for answer in answers}
    return values == {name} if mode == "is" else bool(answers) and name not in values


def step_problem(board: Board, facts: Sequence[Fact], step: Step) -> str | None:
    """Why the deduction does not follow from its clues alone, or None."""
    if any(index < 0 or index >= len(facts) for index in step.clues):
        return f"deduction {step.deduction!r} names a clue that does not exist"
    if not _holds(solve(board, [facts[index] for index in step.clues]), step.deduction):
        return f"deduction {step.deduction!r} does not follow from clues {list(step.clues)}"
    return None


def herring_problem(
    board: Board, facts: Sequence[Fact], herrings: Sequence[int], culprit: str
) -> str | None:
    """Why the red herrings are not honest herrings, or None. A herring is a true clue that
    points at an innocent suspect. The other clues must still give the culprit alone."""
    for index in herrings:
        if not 0 <= index < len(facts):
            return f"herring {index} is not a clue"
        plain = expand_fact(facts[index])
        pointed = (
            plain[1]
            if FACT_SLOTS[plain[0]][0] == "suspect" and not plain[0].startswith("not_")
            else None
        )
        if pointed is None or pointed == culprit:
            return f"herring {index} must point at a suspect who is not the culprit"
    rest = [fact for index, fact in enumerate(facts) if index not in set(herrings)]
    if culprits(board, rest) != frozenset({culprit}):
        return "the clues without the herrings do not give the culprit alone"
    return None
