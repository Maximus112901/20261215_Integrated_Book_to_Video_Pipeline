"""The pack files of one book, joined into one `Book` (ADR 0017, 0002 and 0005).

A book is either one `video_pack.json`, or one `video_pack/case-<nnn>.json` for each case that
the owner marked `video` in the factory. A format 6 folder also holds `video_pack/index.json`. It
names the held cases: cases marked for video that got no new pack in the last run, because the
case failed a check or because its video is made. The pack of a held case is frozen. A newer
export does not block it, and its values never reach the book.

`check-pack`, `import-book` and every later read of an imported book go through here, so they
apply the same rules.
"""

from collections.abc import Collection, Mapping
from dataclasses import replace

from pack_contract.book import Book
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_contract.story import Story
from pack_contract.strict_json import ObjectReader, loads_strict

PACK_FILE_NAME = "video_pack.json"
CASE_FOLDER = "video_pack"
INDEX_NAME = "index.json"
INDEX_PATH = f"{CASE_FOLDER}/{INDEX_NAME}"
INDEX_FORMAT = 6
CASE_ART_ROLE = "case_art"

# Every new case pack of one export holds the same values for these. A held pack is exempt.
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
# What a held pack must still share: it has to be a pack of this book and this story.
IDENTITY_FIELDS = (("book.slug", "slug"),)


def parse_index(text: str) -> tuple[int, ...]:
    """The held cases that `index.json` names. Strict: nothing is repaired."""
    reader = ObjectReader(loads_strict(text), "$")
    version = reader.integer("format_version")
    if version != INDEX_FORMAT:
        raise PackError(f"{INDEX_PATH}: $.format_version", f"unsupported version {version}")
    held = reader.integers("held_cases", minimum=1)
    reader.finish()
    if held != sorted(set(held)):
        raise PackError(f"{INDEX_PATH}: $.held_cases", "must be sorted, with no repeats")
    return tuple(held)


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
    index = files.get(INDEX_PATH)
    held = parse_index(index) if index is not None else None
    packs = {name: text for name, text in files.items() if name != INDEX_PATH}
    if not packs:
        raise PackError("$", "no case pack found")
    books = []
    for name in sorted(packs):
        try:
            book = parse_pack(packs[name], video_grid_sizes=video_grid_sizes)
        except PackError as error:
            raise PackError(f"{name}: {error.path}", error.message, error.grid_id) from error
        if book.book_only_remaining is None:
            raise PackError(f"{name}: $.case", "not a case pack")
        books.append(book)
    return _merge(books, held)


def _number(book: Book) -> int:
    return book.story.mysteries[0].number


def _merge(books: list[Book], held: tuple[int, ...] | None) -> Book:
    books = sorted(books, key=_number)
    held_numbers = set(held or ())
    fresh = [book for book in books if _number(book) not in held_numbers]
    frozen = [book for book in books if _number(book) in held_numbers]
    if held is None:
        # Formats 2 to 5, or a folder written before the index: every pack is new.
        if any(book.format_version >= INDEX_FORMAT for book in books):
            raise PackError(INDEX_PATH, "a format 6 folder needs its index.json")
    elif any(book.format_version not in (INDEX_FORMAT, 7) for book in fresh):
        raise PackError("$.format_version", "a new pack beside index.json must be format 6 or 7")
    # Without a new pack, the highest case stands for the book.
    group = fresh or frozen[-1:]
    first = group[0]
    for other in group[1:]:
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
    for other in books:
        for label, field in IDENTITY_FIELDS:
            if getattr(other, field) != getattr(first, field):
                raise PackError(f"$.{label}", "a held pack is of another book")
        if other.story.pack != first.story.pack:
            raise PackError("$.story.pack", "differs between case packs")

    numbers = [_number(book) for book in books]
    marked = first.mystery_count - first.book_only_remaining
    if len(set(numbers)) != len(numbers):
        raise PackError("$.case.number", f"a case is in two packs: {numbers}")
    if held is not None and (not held_numbers <= set(range(1, first.mystery_count + 1))):
        raise PackError(f"{INDEX_PATH}: $.held_cases", f"the book has {first.mystery_count} cases")
    # A missing pack would make a video case look like a book-only one. A held case may have none.
    accounted = {*numbers, *held_numbers}
    if len(accounted) != marked:
        raise PackError(
            "$.case", f"{marked} cases are marked video, but {len(accounted)} are here or held"
        )

    puzzles = tuple(
        sorted((puzzle for book in books for puzzle in book.puzzles), key=lambda p: p.position)
    )
    positions = [puzzle.position for puzzle in puzzles]
    grid_ids = [grid.grid_id for puzzle in puzzles for grid in puzzle.grids]
    if len(set(positions)) != len(positions) or len(set(grid_ids)) != len(grid_ids):
        raise PackError("$.puzzles", "two case packs hold the same puzzle")

    covers = [_covers(book) for book in fresh or group]
    if any(item != covers[0] for item in covers):
        raise PackError("$.assets", "the cover differs between case packs")
    cases = [asset for book in books for asset in book.assets if asset.role.startswith("case_")]
    warnings = [item for book in books for item in book.warnings]
    warnings += [
        f"case {_number(book)} is held back: its pack is older than the others and is used as it is"
        for book in frozen
    ]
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
        warnings=tuple(dict.fromkeys(warnings)),
        held_cases=tuple(sorted(held_numbers)),
        lenient_paths=_lenient_paths(frozen, fresh or group),
    )


def _paths(book: Book) -> set[str]:
    """Every file that one pack names, with its licence file."""
    found = set()
    for asset in book.assets:
        found |= {asset.path, asset.licence_path}
    for character in book.characters:
        found |= {character.full_path, character.full_licence_path}
        for part in character.parts:
            found |= {part.path, part.licence_path}
    for sheet in book.sheets:
        found |= {sheet.path, sheet.licence_path}
    found.discard(None)
    found.discard("")
    return found


def _lenient_paths(frozen: list[Book], fresh: list[Book]) -> frozenset[str]:
    used_by_new = set().union(*(_paths(book) for book in fresh)) if fresh else set()
    held_only = set().union(*(_paths(book) for book in frozen)) if frozen else set()
    return frozenset(held_only - used_by_new)


def _shared_figures(book: Book) -> tuple:
    return tuple(item for item in book.characters if item.role != "suspect")


def _covers(book: Book) -> tuple:
    return tuple(asset for asset in book.assets if not asset.role.startswith("case_"))
