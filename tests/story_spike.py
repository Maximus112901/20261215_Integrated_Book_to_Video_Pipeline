"""Prototype for the spike of ADR 0019 (story layer). Not product code.

It answers four questions before any Slice is built: does a clue fit the cells no word uses, can the
final-puzzle letters be assigned, can a closed clue grammar reach one answer, and is the decoy word
fair. It reuses the word search placement helper and touches nothing in puzzlebook/.
"""

import re
from dataclasses import dataclass
from itertools import permutations
from random import Random

from puzzlebook.puzzles.wordsearch import DIRECTIONS_BY_DIFFICULTY, _try_place_all

ALL_DIRECTIONS = DIRECTIONS_BY_DIFFICULTY["hard"]
FILLER = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"

# ---------- grid: the clue goes in the first N cells no word uses ----------


@dataclass(frozen=True)
class CaseGrid:
    rows: list[str]
    placements: list[dict]
    message_cells: list[tuple[int, int]]
    attempts: int


def unused_cells(grid: list[list[str]]) -> list[tuple[int, int]]:
    """Cells no word covers, in reading order (row by row, left to right)."""
    return [
        (row, col) for row, cells in enumerate(grid) for col, cell in enumerate(cells) if cell == ""
    ]


def contains_word(rows: list[str], word: str) -> bool:
    """True if the word reads in any of the 8 directions, wherever it sits."""
    size = len(rows)
    for row in range(size):
        for col in range(size):
            for d_row, d_col in ALL_DIRECTIONS:
                end_row, end_col = row + d_row * (len(word) - 1), col + d_col * (len(word) - 1)
                if not (0 <= end_row < size and 0 <= end_col < size):
                    continue
                if all(
                    rows[row + d_row * i][col + d_col * i] == letter
                    for i, letter in enumerate(word)
                ):
                    return True
    return False


def build_case_grid(
    grid_words: list[str],
    missing_word: str,
    clue_letters: str,
    size: int,
    rng: Random,
    max_attempts: int = 200,
    decoy: str | None = None,
) -> CaseGrid | None:
    ordered = sorted(grid_words, key=lambda word: (-len(word), word))
    for attempt in range(1, max_attempts + 1):
        result = _try_place_all(ordered, size, ALL_DIRECTIONS[:3], rng)
        if result is None:
            continue
        grid, placements = result
        # The decoy is not on the printed list, so `placements` (the listed words) leaves it out.
        if decoy is not None and place_decoy(grid, decoy, rng) is None:
            continue
        cells = unused_cells(grid)
        if len(cells) < len(clue_letters):
            continue
        message_cells = cells[: len(clue_letters)]
        for cell, letter in zip(message_cells, clue_letters, strict=True):
            grid[cell[0]][cell[1]] = letter
        rows = ["".join(cell or rng.choice(FILLER) for cell in cells_row) for cells_row in grid]
        if contains_word(rows, missing_word):
            continue
        return CaseGrid(rows, placements, message_cells, attempt)
    return None


def solver_reading(rows: list[str], listed_placements: list[dict], count: int) -> str:
    """What a solver reads: the first `count` cells not covered by a word on the printed list."""
    covered = set()
    for placement in listed_placements:
        for i in range(len(placement["word"])):
            covered.add(
                (placement["row"] + placement["dr"] * i, placement["col"] + placement["dc"] * i)
            )
    cells = [
        (row, col)
        for row in range(len(rows))
        for col in range(len(rows))
        if (row, col) not in covered
    ]
    return "".join(rows[row][col] for row, col in cells[:count])


def place_decoy(grid: list[list[str]], decoy: str, rng: Random) -> list[dict] | None:
    """Put a word that is not on the list into free cells, as the decoy twist would."""
    placed = _try_place_all([decoy], len(grid), ALL_DIRECTIONS[:3], rng)
    if placed is None:
        return None
    # _try_place_all builds its own grid; copy the decoy's cells into ours if they are free.
    decoy_grid, placements = placed
    for row, cells in enumerate(decoy_grid):
        for col, cell in enumerate(cells):
            if cell and grid[row][col] != "":
                return None
    for row, cells in enumerate(decoy_grid):
        for col, cell in enumerate(cells):
            if cell:
                grid[row][col] = cell
    return placements


# ---------- final puzzle: which clue letter goes in which box ----------


def letters_only(text: str) -> str:
    return re.sub(r"[^A-Za-z]", "", text).upper()


def assign_boxes_by_permutation(phrase: str, clues: list[str], rng: Random) -> int:
    """The ADR's first wording: a random box per puzzle. Returns how many puzzles have no letter."""
    boxes = list(range(len(phrase)))
    rng.shuffle(boxes)
    return sum(1 for clue, box in zip(clues, boxes, strict=True) if phrase[box] not in clue)


def assign_boxes_by_matching(phrase: str, clues: list[str], rng: Random) -> list[int] | None:
    """One box per puzzle so that the puzzle's own clue contains the box's letter (Kuhn matching).

    The seeded shuffle keeps the result reproducible and not guessable from the puzzle order."""
    boxes = list(range(len(phrase)))
    rng.shuffle(boxes)
    owner: dict[int, int] = {}

    def try_assign(puzzle: int, seen: set[int]) -> bool:
        for box in boxes:
            if box in seen or phrase[box] not in clues[puzzle]:
                continue
            seen.add(box)
            if box not in owner or try_assign(owner[box], seen):
                owner[box] = puzzle
                return True
        return False

    for puzzle in range(len(clues)):
        if not try_assign(puzzle, set()):
            return None
    box_of_puzzle = {puzzle: box for box, puzzle in owner.items()}
    return [box_of_puzzle[puzzle] for puzzle in range(len(clues))]


# ---------- clues: a closed grammar, rendered text, one answer ----------

SUSPECTS = ["Purser", "Captain", "Chef", "Pianist", "Steward", "Dancer", "Doctor", "Gardener"]
PLACES = [
    "Galley",
    "Library",
    "Engine Room",
    "Ballroom",
    "Sun Deck",
    "Casino",
    "Cabin Nine",
    "Bridge",
]
ITEMS = ["Candlestick", "Rope", "Wrench", "Trophy", "Umbrella", "Telescope", "Poker", "Flare Gun"]

Fact = tuple[str, ...]
TEMPLATES = {
    "at": "The {0} was in the {1}.",
    "not_at": "The {0} was not in the {1}.",
    "carried": "The {0} carried the {1}.",
    "not_carried": "The {0} did not carry the {1}.",
    "not_scene": "Nothing happened in the {0}.",
    "not_weapon": "The {0} was not the weapon.",
    "not_culprit": "The {0} is innocent.",
}


def render_clue(fact: Fact) -> str:
    return TEMPLATES[fact[0]].format(*fact[1:])


@dataclass(frozen=True)
class Mystery:
    suspects: list[str]
    places: list[str]
    items: list[str]


class Board:
    """The solver. The culprit is whoever was at the scene holding the weapon, so the place and
    the item assignments are independent, and an answer is any (suspect, place, item) still
    possible."""

    def __init__(self, mystery: Mystery):
        self.mystery = mystery
        self.place_perms = list(permutations(mystery.places))
        self.item_perms = list(permutations(mystery.items))
        self.banned_suspects: set[str] = set()
        self.banned_places: set[str] = set()
        self.banned_items: set[str] = set()

    def add(self, fact: Fact) -> None:
        kind, subject = fact[0], fact[1]
        position = self.mystery.suspects.index(subject) if subject in self.mystery.suspects else -1
        if kind in ("at", "not_at"):
            self.place_perms = [
                perm for perm in self.place_perms if (perm[position] == fact[2]) == (kind == "at")
            ]
        elif kind in ("carried", "not_carried"):
            self.item_perms = [
                perm
                for perm in self.item_perms
                if (perm[position] == fact[2]) == (kind == "carried")
            ]
        elif kind == "not_scene":
            self.banned_places.add(subject)
        elif kind == "not_weapon":
            self.banned_items.add(subject)
        elif kind == "not_culprit":
            self.banned_suspects.add(subject)
        else:
            raise ValueError(f"Unknown fact kind {kind!r}")

    def answers(self) -> set[tuple[str, str, str]]:
        found = set()
        for position, suspect in enumerate(self.mystery.suspects):
            if suspect in self.banned_suspects:
                continue
            places = {perm[position] for perm in self.place_perms} - self.banned_places
            items = {perm[position] for perm in self.item_perms} - self.banned_items
            found |= {(suspect, place, item) for place in places for item in items}
        return found


def solve(mystery: Mystery, facts: list[Fact]) -> set[tuple[str, str, str]]:
    board = Board(mystery)
    for fact in facts:
        board.add(fact)
    return board.answers()


def true_facts(mystery: Mystery, rng: Random) -> tuple[tuple[str, str, str], list[Fact]]:
    """A random solved world: its truth, and every fact of the grammar that holds in it."""
    places, items = list(mystery.places), list(mystery.items)
    rng.shuffle(places)
    rng.shuffle(items)
    culprit = rng.randrange(len(mystery.suspects))
    truth = (mystery.suspects[culprit], places[culprit], items[culprit])
    facts: list[Fact] = []
    for position, suspect in enumerate(mystery.suspects):
        for place in mystery.places:
            facts.append(("at" if places[position] == place else "not_at", suspect, place))
        for item in mystery.items:
            facts.append(("carried" if items[position] == item else "not_carried", suspect, item))
        if suspect != truth[0]:
            facts.append(("not_culprit", suspect))
    facts += [("not_scene", place) for place in mystery.places if place != truth[1]]
    facts += [("not_weapon", item) for item in mystery.items if item != truth[2]]
    return truth, facts


def greedy_clue_set(mystery: Mystery, truth: tuple[str, str, str], facts: list[Fact]) -> list[Fact]:
    """What a careful author does: always add the fact that leaves the fewest answers, then trim."""
    chosen: list[Fact] = []
    remaining = list(facts)
    while solve(mystery, chosen) != {truth}:
        best = min(remaining, key=lambda fact: len(solve(mystery, [*chosen, fact])))
        chosen.append(best)
        remaining.remove(best)
    for fact in list(chosen):
        rest = [other for other in chosen if other is not fact]
        if solve(mystery, rest) == {truth}:
            chosen = rest
    return chosen


def small_clue_set(
    mystery: Mystery, truth: tuple[str, str, str], facts: list[Fact], rng: Random
) -> list[Fact]:
    """Add random true facts until the answer is unique, then drop any fact that is not needed."""
    pool = list(facts)
    rng.shuffle(pool)
    board, chosen = Board(mystery), []
    for fact in pool:
        board.add(fact)
        chosen.append(fact)
        if board.answers() == {truth}:
            break
    for fact in list(chosen):
        rest = [other for other in chosen if other is not fact]
        if solve(mystery, rest) == {truth}:
            chosen = rest
    return chosen
