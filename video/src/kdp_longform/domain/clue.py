"""The rules of a case file grid: the hidden clue in the unused cells, and the missing word.

They match how the factory builds the grid, so a pack that breaks one describes a different book.
"""

import re

from kdp_longform.domain.book import Grid, grid_form

_DIRECTIONS = tuple((dr, dc) for dr in (-1, 0, 1) for dc in (-1, 0, 1) if (dr, dc) != (0, 0))


def clue_letters(clue: str) -> str:
    """The clue as it sits in a grid: the letters A-Z only, upper case."""
    return re.sub(r"[^A-Za-z]", "", clue).upper()


def clue_prefix(clue: str, letter_count: int) -> str:
    """The sentence as far as its `letter_count`-th letter. All letters give the whole sentence."""
    ends = [match.end() for match in re.finditer(r"[A-Za-z]", clue)]
    if letter_count >= len(ends):
        return clue
    return clue[: ends[letter_count - 1]] if letter_count > 0 else ""


LEFTOVER_GROUP = 5


def leftover_text(letters: str) -> str:
    """The leftover letters in groups, so a long run wraps at the group borders."""
    return " ".join(letters[i : i + LEFTOVER_GROUP] for i in range(0, len(letters), LEFTOVER_GROUP))


def leftover_shown(letter_count: int) -> int:
    """How many characters of `leftover_text` show when `letter_count` letters are lit."""
    return letter_count + max(0, (letter_count - 1) // LEFTOVER_GROUP)


def unused_cells(grid: Grid) -> list[tuple[int, int]]:
    """The cells no placement covers, in reading order (row by row, left to right)."""
    used = {cell for placement in grid.placements for cell in placement.cells()}
    return [
        (row, col) for row in range(grid.size) for col in range(grid.size) if (row, col) not in used
    ]


def clue_cells(grid: Grid, clue: str) -> tuple[tuple[int, int], ...]:
    """The cells that spell the clue: the first unused cells, one per letter.

    Raises `ValueError` when they do not spell it, so a reveal can never light wrong cells.
    """
    letters = clue_letters(clue)
    if not letters:
        raise ValueError("the clue has no letters")
    cells = tuple(unused_cells(grid)[: len(letters)])
    if len(cells) < len(letters):
        raise ValueError(f"the clue needs {len(letters)} unused cells, the grid has {len(cells)}")
    spelled = grid.letters_at(cells)
    if spelled != letters:
        raise ValueError(
            f"the first {len(letters)} unused cells spell {spelled!r}, not {letters!r}"
        )
    return cells


def reads_anywhere(rows: tuple[str, ...], word: str) -> bool:
    """True if the word reads in a straight line in any of the 8 directions."""
    letters = word.upper()
    upper_rows = [row.upper() for row in rows]
    size = len(upper_rows)
    reach = len(letters) - 1
    for row in range(size):
        for col in range(size):
            for dr, dc in _DIRECTIONS:
                if not (0 <= row + dr * reach < size and 0 <= col + dc * reach < size):
                    continue
                if all(
                    upper_rows[row + dr * i][col + dc * i] == letters[i] for i in range(reach + 1)
                ):
                    return True
    return False


def check_case_grid(grid: Grid, words: tuple[str, ...], missing_word: str, clue: str) -> None:
    """Raise `ValueError` unless this grid is a case file grid for these words and this clue."""
    if missing_word not in words:
        raise ValueError(f"the missing word {missing_word!r} is not in the puzzle's words")
    placed = {placement.display for placement in grid.placements}
    if missing_word in placed:
        raise ValueError(f"the missing word {missing_word!r} has a placement")
    unplaced = [word for word in words if word != missing_word and word not in placed]
    if unplaced:
        raise ValueError(f"words with no placement: {', '.join(unplaced)}")
    letters = grid_form(missing_word)
    # Anything else could never match a row, so the check below would pass without checking.
    if re.fullmatch(r"[A-Z]+", letters) is None:
        raise ValueError(f"the missing word {missing_word!r} must be letters A-Z")
    if reads_anywhere(grid.rows, letters):
        raise ValueError(f"the missing word {missing_word!r} reads in the grid")
    clue_cells(grid, clue)
