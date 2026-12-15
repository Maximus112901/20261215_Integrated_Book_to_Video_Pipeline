"""Import a book: validate its pack, check every asset, then store a copy under one slug."""

import hashlib
from collections.abc import Collection
from dataclasses import dataclass
from typing import Protocol

from kdp_longform.application.book_files import CASE_FOLDER, PACK_FILE_NAME, parse_book_files
from kdp_longform.domain.book import Book
from kdp_longform.domain.errors import PackError


class PackSource(Protocol):
    """Where the pack files and their assets are read from. Read-only."""

    def read_packs(self) -> dict[str, bytes]:
        """Each pack by its path inside the book folder (see `book_files`)."""
        ...

    def read_fact_sheets(self) -> dict[str, bytes]:
        """Each cold open fact sheet, as `video_pack/case-<nnn>-cold-open.md` (ADR 0023)."""
        ...

    def read_asset(self, relative_path: str) -> bytes:
        """Raise `FileNotFoundError` if the file is missing or lies outside the pack folder."""
        ...


class BookStore(Protocol):
    """Where imported books are kept: `input/books/<slug>/`."""

    def exists(self, slug: str) -> bool: ...

    def commit(self, slug: str, files: dict[str, bytes], *, replace: bool) -> None:
        """Store all files or none. A failure must leave no partial book behind."""
        ...


@dataclass(frozen=True)
class ImportResult:
    book: Book
    files: tuple[str, ...]


def import_book(
    source: PackSource,
    store: BookStore,
    *,
    video_grid_sizes: Collection[int],
    replace: bool = False,
) -> ImportResult:
    packs = source.read_packs()
    book = parse_book_files(decode_packs(packs), video_grid_sizes=video_grid_sizes)

    if store.exists(book.slug) and not replace:
        raise PackError("$.book.slug", f"book {book.slug!r} is already imported, use --force")

    files: dict[str, bytes] = dict(packs)
    for asset in book.assets:
        _copy_checked(
            source,
            files,
            f"$.assets.{asset.role}",
            asset.path,
            asset.sha256,
            asset.licence_path,
        )
    for i, character in enumerate(book.characters):
        where = f"$.assets.characters[{i}]"
        if character.full_path:
            _copy_checked(
                source,
                files,
                f"{where}.full",
                character.full_path,
                character.full_sha256,
                character.full_licence_path,
            )
        for j, part in enumerate(character.parts):
            _copy_checked(
                source,
                files,
                f"{where}.parts[{j}]",
                part.path,
                part.sha256,
                part.licence_path,
            )

    for i, sheet in enumerate(book.sheets):
        _copy_checked(
            source,
            files,
            f"$.assets.sheets[{i}]",
            sheet.path,
            sheet.sha256,
            sheet.licence_path,
        )

    files |= _checked_sheets(source.read_fact_sheets(), packs)
    store.commit(book.slug, files, replace=replace)
    return ImportResult(book, tuple(sorted(files)))


# A sheet has fewer than 40 lines (the factory's ADR 0043), so this is far above any real one.
MAX_SHEET_BYTES = 64_000


def _checked_sheets(sheets: dict[str, bytes], packs: dict[str, bytes]) -> dict[str, bytes]:
    """The sheets, copied unchanged. Each needs its case pack in this export. Its fields are read
    and checked when a cold open uses it (`cold_open_facts`), against the mystery it names."""
    for name, data in sheets.items():
        pack = name.removesuffix("-cold-open.md") + ".json"
        if pack not in packs:
            raise PackError(f"{name}", "a cold open fact sheet with no case pack beside it")
        if len(data) > MAX_SHEET_BYTES:
            raise PackError(f"{name}", f"larger than {MAX_SHEET_BYTES} bytes")
        try:
            data.decode("utf-8")
        except UnicodeDecodeError as error:
            raise PackError(f"{name}", "not valid UTF-8") from error
    return dict(sheets)


def decode_packs(packs: dict[str, bytes]) -> dict[str, str]:
    try:
        return {name: data.decode("utf-8") for name, data in packs.items()}
    except UnicodeDecodeError as error:
        raise PackError("$", "the pack file is not valid UTF-8") from error


def _is_pack_place(relative_path: str) -> bool:
    """True where the stored book keeps its packs. An asset written there would be read back as
    a pack that was never checked. Windows ignores case and trailing dots and spaces in a name,
    and `name::$DATA` writes to `name`."""
    parts = [part.split(":")[0].rstrip(" .").casefold() for part in relative_path.split("/")]
    return parts == [PACK_FILE_NAME] or parts[0] == CASE_FOLDER


def _copy_checked(
    source: PackSource,
    files: dict[str, bytes],
    json_path: str,
    path: str,
    sha256: str,
    licence_path: str | None,
) -> None:
    """Read one asset, check its hash and add it, with its licence file, to the files to store."""
    if any(name is not None and _is_pack_place(name) for name in (path, licence_path)):
        raise PackError(
            json_path, f"an asset must not use the name {PACK_FILE_NAME} or {CASE_FOLDER}/"
        )
    data = _read(source, path, f"{json_path}.path")
    if hashlib.sha256(data).hexdigest() != sha256:
        raise PackError(f"{json_path}.sha256", f"does not match the bytes of {path}")
    files[path] = data
    # The licence file travels with the asset, as the licence gate needs it next to the book.
    if licence_path is not None:
        files[licence_path] = _read(source, licence_path, f"{json_path}.licence")


def _read(source: PackSource, relative_path: str, json_path: str) -> bytes:
    try:
        return source.read_asset(relative_path)
    except FileNotFoundError as error:
        raise PackError(json_path, f"file not found: {relative_path}") from error
