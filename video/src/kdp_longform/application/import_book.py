"""Import a book: validate its pack, check every asset, then store a copy under one slug."""

import hashlib
from collections.abc import Callable, Collection
from dataclasses import dataclass
from typing import Protocol

from pack_contract.book import Book
from pack_contract.book_files import CASE_FOLDER, PACK_FILE_NAME, parse_book_files
from pack_contract.errors import PackError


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

    def matches(self, slug: str, files: dict[str, bytes]) -> bool:
        """True when the stored book holds exactly these files with these bytes."""
        ...

    def read_stored(self, slug: str, relative_path: str) -> bytes | None:
        """A file of the stored book, or None when it holds none."""
        ...

    def commit(self, slug: str, files: dict[str, bytes], *, replace: bool) -> None:
        """Store all files or none. A failure must leave no partial book behind."""
        ...


@dataclass(frozen=True)
class ImportResult:
    book: Book
    files: tuple[str, ...]
    changed: bool = True  # False: `only_if_changed` found the stored book already the same
    # Files of a held case that changed in the factory after its video was made.
    warnings: tuple[str, ...] = ()


def import_book(
    source: PackSource,
    store: BookStore,
    *,
    video_grid_sizes: Collection[int],
    replace: bool = False,
    only_if_changed: bool = False,
) -> ImportResult:
    """With `only_if_changed`, an imported book whose files are all the same is left alone."""
    packs = source.read_packs()
    book = parse_book_files(decode_packs(packs), video_grid_sizes=video_grid_sizes)

    if store.exists(book.slug) and not (replace or only_if_changed):
        raise PackError("$.book.slug", f"book {book.slug!r} is already imported, use --force")

    files: dict[str, bytes] = dict(packs)
    warnings: list[str] = []

    def copy(json_path: str, path: str, sha256: str, licence_path: str | None) -> None:
        # The factory may have changed a file of a held case after its video was made. The copy
        # imported then is kept, so the case can still be rendered again.
        soft = None
        if {path, licence_path} & book.lenient_paths:
            soft = _Soft(lambda name: store.read_stored(book.slug, name), warnings)
        _copy_checked(source, files, json_path, path, sha256, licence_path, soft)

    for asset in book.assets:
        copy(f"$.assets.{asset.role}", asset.path, asset.sha256, asset.licence_path)
    for i, character in enumerate(book.characters):
        where = f"$.assets.characters[{i}]"
        if character.full_path:
            copy(
                f"{where}.full",
                character.full_path,
                character.full_sha256,
                character.full_licence_path,
            )
        for j, part in enumerate(character.parts):
            copy(f"{where}.parts[{j}]", part.path, part.sha256, part.licence_path)

    for i, sheet in enumerate(book.sheets):
        copy(f"$.assets.sheets[{i}]", sheet.path, sheet.sha256, sheet.licence_path)

    files |= _checked_sheets(source.read_fact_sheets(), packs)
    if only_if_changed and store.exists(book.slug) and store.matches(book.slug, files):
        return ImportResult(book, tuple(sorted(files)), False, tuple(warnings))
    store.commit(book.slug, files, replace=replace or only_if_changed)
    return ImportResult(book, tuple(sorted(files)), True, tuple(warnings))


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


@dataclass(frozen=True)
class _Soft:
    """How a file that only a held case names is read: a fault is a warning, and the copy that an
    earlier import stored is used when it still has the recorded hash."""

    earlier: Callable[[str], bytes | None]
    warnings: list[str]


def _copy_checked(
    source: PackSource,
    files: dict[str, bytes],
    json_path: str,
    path: str,
    sha256: str,
    licence_path: str | None,
    soft: _Soft | None = None,
) -> None:
    """Read one asset, check its hash and add it, with its licence file, to the files to store."""
    if any(name is not None and _is_pack_place(name) for name in (path, licence_path)):
        raise PackError(
            json_path, f"an asset must not use the name {PACK_FILE_NAME} or {CASE_FOLDER}/"
        )
    data = _read_asset(source, path, json_path, sha256, soft)
    if data is not None:
        files[path] = data
    # The licence file travels with the asset, as the licence gate needs it next to the book.
    if licence_path is not None:
        licence = _read_soft(source, licence_path, f"{json_path}.licence", soft)
        if licence is not None:
            files[licence_path] = licence


def _read_asset(
    source: PackSource, path: str, json_path: str, sha256: str, soft: _Soft | None
) -> bytes | None:
    try:
        data = source.read_asset(path)
    except FileNotFoundError as error:
        if soft is None:
            raise PackError(f"{json_path}.path", f"file not found: {path}") from error
        data = None
    if data is not None and hashlib.sha256(data).hexdigest() == sha256:
        return data
    if soft is None:
        raise PackError(f"{json_path}.sha256", f"does not match the bytes of {path}")
    earlier = soft.earlier(path)
    if earlier is not None and hashlib.sha256(earlier).hexdigest() == sha256:
        soft.warnings.append(f"{path}: changed in the factory, kept the copy imported before")
        return earlier
    soft.warnings.append(f"{path}: a held case names it, but it changed and no copy is kept")
    return None


def _read_soft(source: PackSource, path: str, json_path: str, soft: _Soft | None) -> bytes | None:
    try:
        return source.read_asset(path)
    except FileNotFoundError as error:
        if soft is None:
            raise PackError(json_path, f"file not found: {path}") from error
        return soft.earlier(path)
