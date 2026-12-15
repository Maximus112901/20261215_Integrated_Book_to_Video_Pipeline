"""The timeline puzzle's rule: the clues leave exactly one order (ADR 0012).

Pure functions on small numbers, so the book that makes a puzzle and the video that reads one
check the same thing. Events are numbered from 0. An order is the tuple of events from the
first to the last.
"""

from collections.abc import Sequence
from itertools import permutations

KINDS = ("before", "right_after", "first", "last")
MIN_EVENTS = 4
MAX_EVENTS = 7  # 7! = 5040 orders: a brute-force count stays instant

# (kind, event) for "first" and "last". (kind, earlier, later) for the other two.
Clue = tuple


def clue_problem(count: int, clue: Clue) -> str | None:
    """Why the clue is malformed for `count` events, or None."""
    kind = clue[0] if clue else None
    if kind not in KINDS:
        return f"unknown clue kind {kind!r}"
    wanted = 2 if kind in ("first", "last") else 3
    if len(clue) != wanted:
        return f"a {kind} clue has {wanted} parts"
    events = clue[1:]
    if any(not isinstance(event, int) or not 0 <= event < count for event in events):
        return f"a {kind} clue names an event that does not exist"
    if wanted == 3 and clue[1] == clue[2]:
        return f"a {kind} clue names one event twice"
    return None


def holds(order: Sequence[int], clue: Clue) -> bool:
    kind = clue[0]
    if kind == "first":
        return order[0] == clue[1]
    if kind == "last":
        return order[-1] == clue[1]
    earlier, later = order.index(clue[1]), order.index(clue[2])
    return earlier < later if kind == "before" else later == earlier + 1


def orders_fitting(count: int, clues: Sequence[Clue], limit: int = 2) -> list[tuple[int, ...]]:
    """Up to `limit` orders that satisfy every clue. Two are enough to know it is not unique."""
    found: list[tuple[int, ...]] = []
    for order in permutations(range(count)):
        if all(holds(order, clue) for clue in clues):
            found.append(order)
            if len(found) >= limit:
                break
    return found


def timeline_problem(count: int, clues: Sequence[Clue]) -> str | None:
    """Why this is not a puzzle with one solution, or None."""
    if not MIN_EVENTS <= count <= MAX_EVENTS:
        return f"a timeline has {MIN_EVENTS} to {MAX_EVENTS} events, not {count}"
    for clue in clues:
        problem = clue_problem(count, clue)
        if problem:
            return problem
    fitting = orders_fitting(count, clues)
    if not fitting:
        return "no order fits the clues"
    if len(fitting) > 1:
        return "more than one order fits the clues"
    return None


def clue_sentence(clue: Clue, names: Sequence[str]) -> str:
    """The clue as one plain sentence. The names are the event words."""
    kind = clue[0]
    if kind == "first":
        return f"The {names[clue[1]]} came first."
    if kind == "last":
        return f"The {names[clue[1]]} came last."
    first, second = names[clue[1]], names[clue[2]]
    if kind == "before":
        return f"The {first} came before the {second}."
    return f"The {second} came right after the {first}."
