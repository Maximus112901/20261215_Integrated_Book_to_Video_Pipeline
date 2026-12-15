"""The book cap: all videos of one book together show at most N of its printed grids.

Extra video grids do not count (ADR 0005). The count reads the raw spec JSON, so a spec in
any mode counts, and a spec that no longer parses is still counted.
"""

from collections.abc import Iterable

from kdp_longform.application.strict_json import loads_strict
from kdp_longform.domain.book import Book
from kdp_longform.domain.errors import PackError


def _grid_ids(node: object) -> Iterable[str]:
    if isinstance(node, dict):
        for key, value in node.items():
            if key == "grid_id" and isinstance(value, str):
                yield value
            else:
                yield from _grid_ids(value)
    elif isinstance(node, list):
        for item in node:
            yield from _grid_ids(item)


def printed_grids_used(documents: Iterable[str], book: Book) -> set[str]:
    """The printed grids of `book` that these spec texts use. A document of another book, or
    one without a `book_slug`, adds nothing."""
    printed = {
        grid.grid_id for puzzle in book.puzzles for grid in puzzle.grids if grid.source == "print"
    }
    used: set[str] = set()
    for text in documents:
        data = loads_strict(text)
        if isinstance(data, dict) and data.get("book_slug") == book.slug:
            used |= printed.intersection(_grid_ids(data))
    return used


def check_printed_cap(documents: Iterable[str], book: Book, cap: int) -> int:
    """The number of printed grids used. Raises `PackError` when it is over `cap`."""
    used = printed_grids_used(documents, book)
    if len(used) > cap:
        raise PackError(
            "$.rounds", f"the book's videos use {len(used)} printed grids, the cap is {cap}"
        )
    return len(used)
