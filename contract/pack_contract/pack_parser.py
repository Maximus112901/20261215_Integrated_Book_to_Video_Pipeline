"""Parse and validate one video pack (ADR 0002 and 0017 to 0019, formats 2 to 6). Untrusted."""

from collections.abc import Collection
from dataclasses import replace

from pack_contract.book import (
    SLUG_PATTERN,
    AssetRef,
    Book,
    CaseData,
    Grid,
    Placement,
    Puzzle,
    grid_form,
)
from pack_contract.case_pack import AMAZON_URL_PATTERN, parse_case_block
from pack_contract.character import Character
from pack_contract.character_parser import parse_characters
from pack_contract.clue import check_case_grid
from pack_contract.errors import PackError, PackErrors
from pack_contract.pack_fields import SHA256_PATTERN, reject_duplicates, safe_relative_path
from pack_contract.story import Story
from pack_contract.story_parser import match_story, parse_story
from pack_contract.strict_json import ObjectReader, loads_strict

FORMAT_VERSIONS = (2, 3, 4, 5, 6, 7)
# Format 7 lets a story case carry motives, windows, methods and a second fact per clue (ADR 0009).
# Format 6 lets a book with no ASIN yet have a pack, and adds the held cases (ADR 0002, 0005).
NO_LINK_FROM = 6
# The factory records no hash of the export it describes, so currency cannot be proven here.
STALENESS_NOTICE = (
    "cannot tell whether this pack is current. If the book was exported again, "
    "run `puzzlebook video-pack <slug>` in the factory again."
)
# The factory has no licence record for the cover of a published book with a stale export. A
# writer accepts that one warning and no other (ADR 0034, 0005).
EXPECTED_WARNING = "$.assets.cover_pdf.licence: null"
PUZZLE_TYPES = ("wordsearch", "casefile")
GRID_SOURCES = ("print", "video")


def unexpected_warnings(book: Book) -> list[str]:
    """The warnings of a parsed pack that a writer must not produce: an unknown key, keys out of
    order, a CR character. A writer fails on them, so a field it writes is a field that is read."""
    return [item for item in book.warnings if not item.startswith(EXPECTED_WARNING)]


def parse_pack(text: str, *, video_grid_sizes: Collection[int]) -> Book:
    """Return the book, or raise `PackError` / `PackErrors`. Nothing is repaired.

    A wrong `format_version` or a fault in `book` stops at once. Faults inside puzzles are
    collected, so one run lists every bad grid. Unknown keys become warnings on the book.
    """
    warnings: list[str] = []
    data = loads_strict(text)
    root = ObjectReader(data, "$", warnings)
    version = root.integer("format_version")
    if version not in FORMAT_VERSIONS:
        raise PackError(
            "$.format_version",
            f"unsupported version {version}, expected 2, 3, 4, 5, 6 or 7. "
            "Export the book again with a factory that writes this version.",
        )

    book = root.object("book")
    slug = book.text("slug", pattern=SLUG_PATTERN)
    title = book.text("title")
    theme = book.text("theme")
    grid_size = book.integer("grid_size", minimum=1)
    difficulty = book.text("difficulty")
    seed = book.integer("seed")
    added = _parse_book_additions(root, book, version) if version >= 3 else {}
    book.finish()
    case_reader = root.optional_reader("case") if version >= 3 else None

    errors: list[PackError] = []
    puzzles = _parse_puzzles(root, frozenset(video_grid_sizes), errors)
    # A puzzle that failed to parse is absent, so matching it to the story would report nonsense.
    every_puzzle_read = len(puzzles) == len(data["puzzles"])
    skipped_ids = []
    for reader in root.optional_objects("skipped"):
        skipped_ids.append(reader.text("grid_id"))
        # The factory also says why. Only the id is used.
        if reader.has("size"):
            reader.integer("size", minimum=1)
        for key in ("difficulty", "reason"):
            reader.optional_text(key)
        reader.finish()
    skipped = tuple(skipped_ids)
    _collect(errors, reject_duplicates, list(skipped), "$.skipped", "grid_id")
    present = {grid.grid_id for puzzle in puzzles for grid in puzzle.grids}
    for grid_id in skipped:
        if grid_id in present:
            errors.append(PackError("$.skipped", "grid is both skipped and present", grid_id))
    assets_reader = root.object("assets")
    characters, sheets = parse_characters(assets_reader, version)
    assets = _parse_assets(assets_reader, version)
    _collect(errors, reject_duplicates, [asset.path for asset in assets], "$.assets", "asset path")
    story = None
    try:
        story_reader = root.optional_reader("story")
        case_pack = case_reader is not None
        story = None
        if story_reader is not None:
            story = parse_story(story_reader, case_pack=case_pack, version=version)
        if every_puzzle_read:
            errors.extend(match_story(story, puzzles))
        if version >= 3 and not errors:
            additions, story = _parse_case_additions(case_reader, story, puzzles, assets, added)
            added |= additions
        if not errors:
            characters = _place_suspects(characters, story, case_reader is not None, warnings)
    except PackError as error:
        errors.append(error)
    root.finish()
    if errors:
        raise errors[0] if len(errors) == 1 else PackErrors(errors)

    if "\r" in text:
        warnings.append("$: the file has CR characters, the factory writes LF only")
    unsorted_path = _first_unsorted(data, "$")
    if unsorted_path is not None:
        warnings.append(f"$: keys are not sorted at {unsorted_path}, the factory sorts them")
    return Book(
        slug,
        title,
        theme,
        grid_size,
        difficulty,
        seed,
        puzzles,
        assets,
        story,
        skipped,
        characters,
        tuple(warnings),
        format_version=version,
        sheets=sheets,
        **added,
    )


def _parse_book_additions(root: ObjectReader, book: ObjectReader, version: int) -> dict:
    """The format 3 fields of `book` and the hashes of the export the pack describes."""
    # A null link breaks a reader that expects text, so it is allowed from format 6 only.
    no_link = version >= NO_LINK_FROM and book.is_null("amazon_url")
    added = {
        "amazon_url": "" if no_link else book.text("amazon_url", pattern=AMAZON_URL_PATTERN),
        "series_line": book.nullable_text("series_line"),
        "puzzle_count": book.integer("puzzle_count", minimum=1),
        "mystery_count": book.integer("mystery_count", minimum=0),
    }
    export = root.object("export")
    added["export_hashes"] = tuple(
        export.text(key, pattern=SHA256_PATTERN) for key in ("book_json_sha256", "interior_sha256")
    )
    # The owner's notes differ for each case, so their hash is checked and not kept.
    if export.has("notes_sha256"):
        export.text("notes_sha256", pattern=SHA256_PATTERN)
    export.finish()
    return added


def _parse_case_additions(
    case_reader: ObjectReader | None,
    story: Story | None,
    puzzles: tuple[Puzzle, ...],
    assets: tuple[AssetRef, ...],
    added: dict,
) -> tuple[dict, Story | None]:
    """The book fields a case block adds, and the story with the owner's notes on its case."""
    if added["puzzle_count"] < len(puzzles):
        raise PackError("$.book.puzzle_count", f"is below the {len(puzzles)} puzzles here")
    if case_reader is None:
        if story is not None or added["mystery_count"]:
            raise PackError("$.case", "required: a pack with mysteries is a case pack")
        return {}, story
    if story is None:
        raise PackError("$.story", "required: a case pack holds its case")
    mystery = story.mysteries[0]
    remaining, notes = parse_case_block(case_reader, mystery, puzzles, added["mystery_count"])
    for asset in assets:
        if asset.mystery not in (None, mystery.number):
            key = "backgrounds" if asset.role.startswith("case_background") else "case_art"
            raise PackError(f"$.assets.{key}.mystery", "names a case that is not in this pack")
    story = Story(story.pack, (replace(mystery, notes=notes),))
    return {"book_only_remaining": remaining}, story


def _place_suspects(
    characters: tuple[Character, ...],
    story: Story | None,
    case_pack: bool,
    warnings: list[str],
) -> tuple[Character, ...]:
    """Give each suspect its case. A figure whose name is no suspect is kept with a warning, as
    the factory's own fixture has one. No screen asks for it, and a suspect with no figure stops
    the render."""
    placed = []
    for character in characters:
        if character.role == "suspect":
            if story is None or not case_pack:
                raise PackError("$.assets.characters", "only a case pack has suspects")
            mystery = story.mysteries[0]
            if character.name not in mystery.suspects:
                warnings.append(
                    f"$.assets.characters: {character.name!r} is not a suspect of the case"
                )
            character = replace(character, mystery=mystery.number)
        placed.append(character)
    return tuple(placed)


def _collect(errors: list[PackError], check, *args) -> None:
    try:
        check(*args)
    except PackError as error:
        errors.append(error)


def _first_unsorted(value, path: str) -> str | None:
    try:
        if isinstance(value, dict):
            if list(value) != sorted(value):
                return path
            children = ((f"{path}.{key}", child) for key, child in value.items())
        elif isinstance(value, list):
            children = ((f"{path}[{i}]", child) for i, child in enumerate(value))
        else:
            return None
        for child_path, child in children:
            found = _first_unsorted(child, child_path)
            if found is not None:
                return found
    except RecursionError:
        return None
    return None


def _parse_puzzles(
    root: ObjectReader, video_grid_sizes: frozenset[int], errors: list[PackError]
) -> tuple[Puzzle, ...]:
    readers = root.objects("puzzles")
    if not readers:
        raise PackError("$.puzzles", "must have at least one puzzle")
    puzzles = []
    for reader in readers:
        try:
            puzzles.append(_parse_puzzle(reader, video_grid_sizes, errors))
        except PackError as error:
            errors.append(error)
    _collect(
        errors, reject_duplicates, [puzzle.position for puzzle in puzzles], "$.puzzles", "position"
    )
    grid_ids = [grid.grid_id for puzzle in puzzles for grid in puzzle.grids]
    _collect(errors, reject_duplicates, grid_ids, "$.puzzles", "grid_id")
    return tuple(puzzles)


def _parse_puzzle(
    reader: ObjectReader, video_grid_sizes: frozenset[int], errors: list[PackError]
) -> Puzzle:
    position = reader.integer("position", minimum=1)
    puzzle_type = reader.choice("type", PUZZLE_TYPES)
    subtheme = reader.text("subtheme", allow_empty=True)
    words = reader.texts("words")
    if not words:
        raise PackError(f"{reader.path}.words", "must have at least one word")
    # Two display words with one grid form would make the placement-to-word mapping ambiguous.
    reject_duplicates([grid_form(word) for word in words], f"{reader.path}.words", "word")
    display_by_grid_form = {grid_form(word): word for word in words}
    case = None
    if puzzle_type == "casefile":
        case = CaseData(
            reader.integer("mystery", minimum=1), reader.text("missing_word"), reader.text("clue")
        )

    # A bad grid is recorded and skipped so the other grids are still checked.
    parsed_grids = []
    errors_before = len(errors)
    for grid_reader in reader.objects("grids"):
        try:
            grid = _parse_grid(grid_reader, display_by_grid_form, video_grid_sizes)
            if case is not None:
                _check_case_grid(grid, tuple(words), case, grid_reader.path)
            parsed_grids.append(grid)
        except PackError as error:
            errors.append(error)
    grids = tuple(parsed_grids)
    print_grids = [grid for grid in grids if grid.source == "print"]
    # A failed grid is missing from `grids`, so counting then would report a false second fault.
    if len(errors) == errors_before and len(print_grids) != 1:
        raise PackError(
            f"{reader.path}.grids", f"must have exactly one print grid, found {len(print_grids)}"
        )
    reader.finish()
    return Puzzle(position, puzzle_type, subtheme, tuple(words), grids, case)


def _check_case_grid(grid: Grid, words: tuple[str, ...], case: CaseData, path: str) -> None:
    try:
        check_case_grid(grid, words, case.missing_word, case.clue)
    except ValueError as error:
        raise PackError(path, str(error), grid.grid_id) from error


def _parse_grid(
    reader: ObjectReader,
    display_by_grid_form: dict[str, str],
    video_grid_sizes: frozenset[int],
) -> Grid:
    grid_id = reader.text("grid_id")
    try:
        return _parse_grid_body(reader, grid_id, display_by_grid_form, video_grid_sizes)
    except PackError as error:
        raise error.in_grid(grid_id) from error


def _parse_grid_body(
    reader: ObjectReader,
    grid_id: str,
    display_by_grid_form: dict[str, str],
    video_grid_sizes: frozenset[int],
) -> Grid:
    source = reader.choice("source", GRID_SOURCES)
    size = reader.integer("size", minimum=1)
    if source == "video" and size not in video_grid_sizes:
        allowed = ", ".join(str(item) for item in sorted(video_grid_sizes))
        raise PackError(f"{reader.path}.size", f"a video grid must be one of {allowed} cells")
    difficulty = reader.text("difficulty")
    seed = reader.integer("seed")
    rows = tuple(reader.texts("rows"))
    _check_rows(rows, size, f"{reader.path}.rows")
    placement_readers = reader.objects("placements")
    reader.finish()

    # Build the grid first so each placement is checked against the letters it points at.
    grid = Grid(grid_id, source, size, difficulty, seed, rows, ())
    placements = tuple(
        _parse_placement(item, grid, display_by_grid_form) for item in placement_readers
    )
    reject_duplicates([item.word for item in placements], f"{reader.path}.placements", "word")
    return Grid(grid_id, source, size, difficulty, seed, rows, placements)


def _check_rows(rows: tuple[str, ...], size: int, path: str) -> None:
    if len(rows) != size:
        raise PackError(path, f"has {len(rows)} rows, expected {size}")
    for i, row in enumerate(rows):
        if len(row) != size:
            raise PackError(f"{path}[{i}]", f"has {len(row)} cells, expected {size}")
        if not row.isalpha():
            raise PackError(f"{path}[{i}]", "must contain letters only")


def _parse_placement(
    reader: ObjectReader, grid: Grid, display_by_grid_form: dict[str, str]
) -> Placement:
    word = reader.text("word")
    row = reader.integer("row", minimum=0, maximum=grid.size - 1)
    col = reader.integer("col", minimum=0, maximum=grid.size - 1)
    dr = reader.integer("dr", minimum=-1, maximum=1)
    dc = reader.integer("dc", minimum=-1, maximum=1)
    reader.finish()
    if dr == 0 and dc == 0:
        raise PackError(reader.path, "dr and dc must not both be 0")
    display = display_by_grid_form.get(word.upper())
    if display is None or word != word.upper():
        raise PackError(f"{reader.path}.word", f"{word!r} is not a word of this puzzle")

    placement = Placement(word, display, row, col, dr, dc)
    last_row, last_col = placement.cells()[-1]
    if not (0 <= last_row < grid.size and 0 <= last_col < grid.size):
        raise PackError(reader.path, "the word runs outside the grid")
    spelled = grid.spelled_by(placement)
    if spelled != word:
        raise PackError(reader.path, f"cells spell {spelled!r}, not {word!r}")
    return placement


def _parse_assets(reader: ObjectReader, version: int) -> tuple[AssetRef, ...]:
    """Flatten `{cover_pdf, cover_art, case_art[], backgrounds[]}`. Each role names the entry it
    came from."""
    assets = [_parse_asset(reader.object("cover_pdf"), "cover_pdf")]
    # The factory writes no cover art when the design is not built on one picture.
    cover_art = reader.optional_reader("cover_art")
    if cover_art is not None:
        assets.append(_parse_asset(cover_art, "cover_art"))
    for i, item in enumerate(reader.optional_objects("case_art")):
        if version == 2:
            assets.append(_parse_asset(item, f"case_art[{i}]"))
            continue
        # Format 3 names the case of each picture and adds a 16:9 copy, which is only stored.
        mystery = item.integer("mystery", minimum=1)
        video_use = item.boolean("video_use") if version >= 5 else None
        png = _parse_asset(item.object("png"), f"case_png[{i}]", mystery, video_use)
        assets += [_parse_asset(item, f"case_art[{i}]", mystery, video_use), png]
    if version >= 5:
        assets += _parse_backgrounds(reader)
    reader.finish()
    return tuple(assets)


def _parse_backgrounds(reader: ObjectReader) -> list[AssetRef]:
    """The colour room of a case, with no figures. A case may have none. The `case_` roles keep
    them with their case when case packs are merged."""
    assets, mysteries = [], []
    for i, item in enumerate(reader.optional_objects("backgrounds")):
        mystery = item.integer("mystery", minimum=1)
        mysteries.append(mystery)
        video_use = item.boolean("video_use")
        png = _parse_asset(item.object("png"), f"case_background_png[{i}]", mystery, video_use)
        assets += [_parse_asset(item, f"case_background[{i}]", mystery, video_use), png]
    reject_duplicates(mysteries, f"{reader.path}.backgrounds", "mystery")
    return assets


def _parse_asset(
    reader: ObjectReader, role: str, mystery: int | None = None, video_use: bool | None = None
) -> AssetRef:
    path = safe_relative_path(reader, "path")
    sha256 = reader.text("sha256", pattern=SHA256_PATTERN)
    # The factory has no licence record for the cover of a published book with a stale export.
    # No other asset may lack one.
    if role == "cover_pdf" and reader.is_null("licence"):
        licence_path = None
        reader.warn("licence", "null, the cover has no licence record and must not be drawn")
    else:
        licence_path = safe_relative_path(reader, "licence")
    reader.finish()
    return AssetRef(role, path, sha256, licence_path, mystery, video_use)
