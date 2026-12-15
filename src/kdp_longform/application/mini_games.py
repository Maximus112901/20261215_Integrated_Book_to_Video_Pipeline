"""Builds the five mini games of ADR 0016 from a case's own data.

"Suspect lineup" and "Which room?" use only a clue that the viewer has already seen, with the
name blanked. A later clue would give a puzzle away.
"""

import random
import re
import string

from kdp_longform.domain.book import Grid, Puzzle
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.mini_game import GamePlan
from kdp_longform.domain.story import FACT_SLOTS, Mystery, gives_away

BLANK = "_____"
CROP = 6  # cells per side of a "spot the difference" crop
CHANGES = 3  # a spec with no word for the game
SPELLED = (4, 5)  # length of the word that the changed letters spell (ADR 0020)
CLUE_GAMES = ("lineup", "which_room")
WORD_GAMES = ("scrambled", "missing_letters")


def clue_answer(kind: str, mystery: Mystery, index: int) -> str:
    """The name that a clue game asks for in clue `index`, or "" when the clue cannot be used."""
    fact = mystery.clues[index]
    if kind == "lineup":
        return fact.names[0] if fact.kind == "not_culprit" else ""
    pairs = zip(FACT_SLOTS[fact.kind], fact.names, strict=False)
    return next((name for slot, name in pairs if slot == "place"), "")


def _blanked(sentence: str, name: str, where: str) -> str:
    blanked, count = re.subn(re.escape(name), BLANK, sentence, flags=re.IGNORECASE)
    if not count:
        raise PackError(where, f"the clue does not say {name!r}")
    return blanked


def scrambled(word: str, seed: str) -> str:
    """The letters of the word in another order. Spaces leave with the order."""
    letters = [letter for letter in word.upper() if letter.isalpha()]
    mixed = list(letters)
    chance = random.Random(seed)
    for _ in range(20):
        chance.shuffle(mixed)
        if mixed != letters:
            return "".join(mixed)
    raise PackError("word", f"{word!r} cannot be scrambled")


def with_blanks(word: str, seed: str) -> str:
    """Two blanks in a word of up to five letters, else three. The first letter stays."""
    places = [i for i, letter in enumerate(word) if letter.isalpha()][1:]
    count = 2 if len(places) < 5 else 3
    if len(places) < count:
        raise PackError("word", f"{word!r} is too short for blanks")
    hidden = set(random.Random(seed).sample(places, count))
    return "".join("_" if i in hidden else letter for i, letter in enumerate(word.upper()))


def changed_crop(grid: Grid, seed: str, word: str = ""):
    """A window of the grid, a copy with changed letters, and where they are.

    With a `word` the new letters are that word's, one per changed cell in reading order. With
    none, three cells get other letters."""
    chance = random.Random(seed)
    cells_of_crop = [(row, col) for row in range(CROP) for col in range(CROP)]
    for _ in range(200):
        top = chance.randrange(grid.size - CROP + 1)
        left = chance.randrange(grid.size - CROP + 1)
        rows = tuple(row[left : left + CROP].upper() for row in grid.rows[top : top + CROP])
        cells = tuple(sorted(chance.sample(cells_of_crop, len(word) or CHANGES)))
        if word:
            letters = list(word.upper())
        else:
            letters = [
                chance.choice([x for x in string.ascii_uppercase if x != rows[row][col]])
                for row, col in cells
            ]
        # Every changed cell must show a change, or the word would have a gap.
        if all(rows[row][col] != letter for (row, col), letter in zip(cells, letters, strict=True)):
            break
    else:
        raise PackError("word", f"{word!r} cannot be hidden in this grid")
    copy = [list(row) for row in rows]
    for (row, col), letter in zip(cells, letters, strict=True):
        copy[row][col] = letter
    return rows, tuple("".join(row) for row in copy), cells


def check_placed(word: str, grid: Grid, where: str) -> None:
    if word not in {placement.display for placement in grid.placements}:
        raise PackError(f"{where}.word", f"{word!r} is not a placed word of {grid.grid_id}")


def _check_spelled(word: str, mystery: Mystery, grid: Grid, where: str) -> None:
    """The spelled word is a placed word of this puzzle, short, and no part of the answer."""
    check_placed(word, grid, where)
    if not (word.isalpha() and len(word) in SPELLED):
        raise PackError(f"{where}.word", f"{word!r} must be one word of 4 or 5 letters")
    solution = mystery.solution
    if any(gives_away(word, name) for name in (solution.culprit, solution.place, solution.item)):
        raise PackError(f"{where}.word", f"{word!r} is part of the answer")


def build_game(
    kind: str,
    mystery: Mystery,
    puzzles: list[Puzzle],
    after_index: int,
    grid: Grid,
    *,
    seed: int,
    clue_puzzle: int = 0,
    word: str = "",
    where: str = "breaks",
) -> GamePlan:
    """`after_index` is the video puzzle the game follows, from 0. `clue_puzzle` is the book
    position of the puzzle whose clue a clue game reads."""
    key = f"{seed}-{puzzles[after_index].position}-{kind}"
    if kind in CLUE_GAMES:
        positions = [puzzle.position for puzzle in puzzles[: after_index + 1]]
        if clue_puzzle not in positions:
            raise PackError(f"{where}.clue", f"must be a puzzle already solved: {positions}")
        index = positions.index(clue_puzzle)
        answer = clue_answer(kind, mystery, index)
        if not answer:
            raise PackError(f"{where}.clue", f"the clue of puzzle {clue_puzzle} cannot be used")
        cards = mystery.suspects if kind == "lineup" else mystery.places
        question = "Which suspect does this clear?" if kind == "lineup" else "Which room?"
        sentence = _blanked(puzzles[index].case.clue, answer, where)
        return GamePlan(
            kind, question, answer, sentence, cards=cards, answer_index=cards.index(answer)
        )
    if kind in WORD_GAMES:
        check_placed(word, grid, where)
        if kind == "scrambled":
            question = "Unscramble a word from the last puzzle"
            return GamePlan(kind, question, word, letters=scrambled(word, key))
        question = "Fill the blanks: a word from the last puzzle"
        return GamePlan(kind, question, word, letters=with_blanks(word, key))
    if kind == "spot_difference":
        question, answer = "Three letters changed. Find them", "Here they are"
        if word:
            _check_spelled(word, mystery, grid, where)
            question = f"{len(word)} letters changed. Read them in order"
            answer = f"They spell {word.upper()}"
        rows, copy, cells = changed_crop(grid, key, word)
        return GamePlan(
            kind,
            question,
            answer,
            rows=rows,
            changed_rows=copy,
            changed=cells,
        )
    raise PackError(where, f"unknown game {kind!r}")
