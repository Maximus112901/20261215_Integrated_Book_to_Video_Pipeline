"""A small word search for the Tidewater story, from the story's own word list.

Seeded, so the same words give the same grid. Every word is placed in a straight line; the
placement is stored so the video can light exactly the cells that spell a word.
"""
import random
import string

DIRECTIONS = [(0, 1), (1, 0), (1, 1), (0, -1), (-1, 0), (-1, -1), (1, -1), (-1, 1)]


def make_grid(words: list[str], size: int = 12, seed: int = 1893) -> dict:
    rng = random.Random(seed)
    cells = [[""] * size for _ in range(size)]
    placements = {}
    for word in sorted(words, key=len, reverse=True):
        word = word.upper()
        for _ in range(2000):
            d_row, d_col = rng.choice(DIRECTIONS[:6])  # no up-right / down-left diagonals: easier to read
            row, col = rng.randrange(size), rng.randrange(size)
            end_row, end_col = row + d_row * (len(word) - 1), col + d_col * (len(word) - 1)
            if not (0 <= end_row < size and 0 <= end_col < size):
                continue
            path = [(row + d_row * i, col + d_col * i) for i in range(len(word))]
            if all(cells[r][c] in ("", ch) for (r, c), ch in zip(path, word)):
                for (r, c), ch in zip(path, word):
                    cells[r][c] = ch
                placements[word] = {"row": row, "col": col, "d_row": d_row, "d_col": d_col}
                break
        else:
            raise RuntimeError(f"could not place {word}")
    for r in range(size):
        for c in range(size):
            if not cells[r][c]:
                cells[r][c] = rng.choice(string.ascii_uppercase)
    return {"size": size, "rows": ["".join(row) for row in cells], "placements": placements}


def word_cells(puzzle: dict, word: str) -> list[tuple[int, int]]:
    p = puzzle["placements"][word.upper()]
    return [(p["row"] + p["d_row"] * i, p["col"] + p["d_col"] * i) for i in range(len(word))]


def check(puzzle: dict) -> None:
    """The cells of every placement spell the word (the reveal must be exact)."""
    for word in puzzle["placements"]:
        spelled = "".join(puzzle["rows"][r][c] for r, c in word_cells(puzzle, word))
        if spelled != word:
            raise AssertionError(f"{word} placement spells {spelled}")
