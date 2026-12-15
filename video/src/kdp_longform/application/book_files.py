"""The pack files of one book, joined into one `Book` (ADR 0017).

A book is either one `video_pack.json`, or one `video_pack/case-<nnn>.json` for each case that
the owner marked `video` in the factory. `check-pack`, `import-book` and every later read of an
imported book go through here, so they apply the same rules.
"""

from collections.abc import Collection, Mapping
from dataclasses import replace

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.book import Book
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.story import Story

PACK_FILE_NAME = "video_pack.json"
CASE_FOLDER = "video_pack"
CASE_ART_ROLE = "case_art"

# Every case pack of one export holds the same values for these.
SHARED_FIELDS = (
    ("book.slug", "slug"),
    ("book.title", "title"),
    ("book.theme", "theme"),
    ("book.grid_size", "grid_size"),
    ("book.difficulty", "difficulty"),
    ("book.seed", "seed"),
    ("book.amazon_url", "amazon_url"),
    ("book.series_line", "series_line"),
    ("book.puzzle_count", "puzzle_count"),
    ("book.mystery_count", "mystery_count"),
    ("case.book_only_remaining", "book_only_remaining"),
    ("export", "export_hashes"),
    ("format_version", "format_version"),
)


def parse_book_files(files: Mapping[str, str], *, video_grid_sizes: Collection[int]) -> Book:
    """`files` maps each pack's path inside the book folder to its text."""
    if PACK_FILE_NAME in files:
        if len(files) != 1:
            raise PackError("$", f"{PACK_FILE_NAME} and case packs cannot be one book")
        book = parse_pack(files[PACK_FILE_NAME], video_grid_sizes=video_grid_sizes)
        if book.book_only_remaining is not None:
            raise PackError(
                "$.case", f"this is one case pack. Pass the folder {CASE_FOLDER} that holds them"
            )
        return book
    if not files:
        raise PackError("$", "no case pack found")
    books = []
    for name in sorted(files):
        try:
            book = parse_pack(files[name], video_grid_sizes=video_grid_sizes)
        except PackError as error:
            raise PackError(f"{name}: {error.path}", error.message, error.grid_id) from error
        if book.book_only_remaining is None:
            raise PackError(f"{name}: $.case", "not a case pack")
        books.append(book)
    return _merge(books)


def _merge(books: list[Book]) -> Book:
    books = sorted(books, key=lambda book: book.story.mysteries[0].number)
    first = books[0]
    for other in books[1:]:
        for label, field in SHARED_FIELDS:
            if getattr(other, field) != getattr(first, field):
                raise PackError(
                    f"$.{label}",
                    "differs between case packs. Run video-pack in the factory again",
                )
        # The detective and the dog are the same in every case. Suspects differ.
        for who, same in (
            ("detective", other.detective == first.detective),
            ("dog", other.companion == first.companion),
        ):
            if not same:
                raise PackError(
                    "$.assets.characters",
                    f"the {who} differs between case packs. Run video-pack in the factory again",
                )
        if other.story.pack != first.story.pack:
            raise PackError("$.story.pack", "differs between case packs")

    numbers = [book.story.mysteries[0].number for book in books]
    marked = first.mystery_count - first.book_only_remaining
    if len(set(numbers)) != len(numbers):
        raise PackError("$.case.number", f"a case is in two packs: {numbers}")
    # A missing pack would make a video case look like a book-only one.
    if len(numbers) != marked:
        raise PackError(
            "$.case", f"{marked} cases are marked video, but {len(numbers)} case packs are here"
        )

    puzzles = tuple(
        sorted((puzzle for book in books for puzzle in book.puzzles), key=lambda p: p.position)
    )
    positions = [puzzle.position for puzzle in puzzles]
    grid_ids = [grid.grid_id for puzzle in puzzles for grid in puzzle.grids]
    if len(set(positions)) != len(positions) or len(set(grid_ids)) != len(grid_ids):
        raise PackError("$.puzzles", "two case packs hold the same puzzle")

    covers = [_covers(book) for book in books]
    if any(item != covers[0] for item in covers):
        raise PackError("$.assets", "the cover differs between case packs")
    cases = [asset for book in books for asset in book.assets if asset.role.startswith("case_")]
    return replace(
        first,
        puzzles=puzzles,
        assets=(*covers[0], *cases),
        story=Story(first.story.pack, tuple(book.story.mysteries[0] for book in books)),
        characters=(
            *_shared_figures(first),
            *(item for book in books for item in book.characters if item.role == "suspect"),
        ),
        sheets=tuple(dict.fromkeys(item for book in books for item in book.sheets)),
        skipped_grid_ids=tuple(item for book in books for item in book.skipped_grid_ids),
        warnings=tuple(dict.fromkeys(item for book in books for item in book.warnings)),
    )


def _shared_figures(book: Book) -> tuple:
    return tuple(item for item in book.characters if item.role != "suspect")


def _covers(book: Book) -> tuple:
    return tuple(asset for asset in book.assets if not asset.role.startswith("case_"))
