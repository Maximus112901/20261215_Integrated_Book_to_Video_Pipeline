"""The rules of a break game. The words are the book's: a break never invents a word."""

from kdp_longform.domain.book import Book, Grid, Puzzle
from kdp_longform.domain.errors import PackError

OPTION_COUNT = 4


def decoy_candidates(book: Book, puzzle: Puzzle, mysteries: tuple[int, ...] = ()) -> list[str]:
    """Words of other puzzles of the book that the odd one out may use as its decoy.

    A decoy is no word of this puzzle's list, and no puzzle's missing word: a missing word on
    the screen would hint at a hidden clue. With `mysteries`, only a word of those filmed
    mysteries may appear, because a book-only case keeps its words to the book (ADR 0016).
    """
    own = set(puzzle.words)
    hidden = {item.case.missing_word for item in book.puzzles if item.case}
    found: list[str] = []
    for other in book.puzzles:
        if other.position == puzzle.position:
            continue
        if mysteries and other.case and other.case.mystery not in mysteries:
            continue
        found += [word for word in other.words if word not in own and word not in hidden]
    return list(dict.fromkeys(found))


def odd_one_out_index(
    book: Book, puzzle: Puzzle, grid: Grid, options: tuple[str, ...], where: str
) -> int:
    """The index of the decoy: the one option that is no word of the puzzle's list.

    Raises `PackError` unless there are four different options, three of them placed in `grid`,
    and the fourth is a word that `decoy_candidates` allows.
    """
    if len(options) != OPTION_COUNT or len(set(options)) != OPTION_COUNT:
        raise PackError(where, f"needs {OPTION_COUNT} different words")
    placed = {placement.display for placement in grid.placements}
    outside = [i for i, word in enumerate(options) if word not in placed]
    if len(outside) != 1:
        raise PackError(
            where,
            f"exactly 3 words must be placed in {grid.grid_id}, got {OPTION_COUNT - len(outside)}",
        )
    decoy = options[outside[0]]
    if decoy not in decoy_candidates(book, puzzle):
        raise PackError(
            f"{where}[{outside[0]}]",
            f"{decoy!r} is no word of another puzzle of the book, or it is in this puzzle's list "
            "or is a missing word",
        )
    return outside[0]
