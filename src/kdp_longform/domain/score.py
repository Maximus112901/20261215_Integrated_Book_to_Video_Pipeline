"""The viewer counts their own score (ADR 0020). The video cannot know it, so it only says how
many timed words there were and which rank each total earns."""

import math
from collections.abc import Sequence


def ask_line(words: int) -> str:
    """What the case board asks after a puzzle with `words` timed words."""
    return f"How many of the {words} did you beat the clock on?"


def rank_lines(total: int, names: Sequence[str], from_shares: Sequence[float]) -> tuple[str, ...]:
    """One line per rank, lowest first. A rank starts at its share of `total`."""
    starts = [math.ceil(total * share) for share in from_shares]
    ends = [start - 1 for start in starts[1:]] + [total]
    return tuple(
        f"{start} to {end}: {name}" if end > start else f"{start}: {name}"
        for name, start, end in zip(names, starts, ends, strict=True)
        if end >= start
    )
