"""Which box of the final puzzle each puzzle's letter fills (ADR 0019, item 4)."""

from random import Random

from puzzlebook.puzzles.casefile import clue_letters


def phrase_letters(phrase: str) -> str:
    """The phrase as it fills the boxes: letters only, upper case."""
    return clue_letters(phrase)


def assign_boxes(phrase: str, clues: list[str], rng: Random) -> list[int] | None:
    """One box per puzzle so that the puzzle's own clue contains the box's letter, or None.

    A plain random permutation leaves puzzles with no usable letter (the spike measured a median
    of 9 of 60), so this is a bipartite matching. Its existence does not depend on the order of
    the shuffle, only the chosen boxes do; the seeded shuffle keeps those reproducible and not
    readable from the puzzle order. `clues` may be fewer than the boxes (a partly written book):
    a matching for those is necessary, not sufficient, for the whole book.
    """
    letters = phrase_letters(phrase)
    clue_sets = [set(clue_letters(clue)) for clue in clues]
    boxes = list(range(len(letters)))
    rng.shuffle(boxes)
    owner: dict[int, int] = {}

    def try_assign(puzzle: int, seen: set[int]) -> bool:
        for box in boxes:
            if box in seen or letters[box] not in clue_sets[puzzle]:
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


def stuck_letters(phrase: str, clues: list[str]) -> list[str]:
    """Phrase letters that no clue holds at all: the plainest reason a matching fails."""
    present = set().union(*(set(clue_letters(clue)) for clue in clues)) if clues else set()
    return sorted(set(phrase_letters(phrase)) - present)
