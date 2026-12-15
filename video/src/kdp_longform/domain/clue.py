"""How a reveal shows a hidden clue. The grid rules themselves are in `pack_contract.clue`."""

import re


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
