"""Scratch exports of a book, with and without its interior art, for the owner to look at.

An export records provenance events and reads designs/ under its root, so a preview runs on a copy
of the database with a scratch root, in a new folder under previews/ or outside the project
(ADR 0025). The project's database, designs/ and out/ are only read.
"""

import sqlite3
from contextlib import closing
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlmodel import Session, select

from puzzlebook.compliance import Answer, book_disclosure
from puzzlebook.config import DEFAULT_CONFIG_PATH, Config
from puzzlebook.content import book_spec, load_screens
from puzzlebook.core.books import book_config, book_content_spec
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import effective_solutions_per_page
from puzzlebook.core.migrations import copy_database
from puzzlebook.core.models import Book
from puzzlebook.core.paths import book_assets
from puzzlebook.design import (
    CoverDesign,
    InteriorArt,
    check_case_art_folder,
    has_cover_design,
    pack_art_folder,
    resolve_design,
    write_opted_in_root,
)
from puzzlebook.export import (
    EDGE,
    CoverChoice,
    design_name,
    export_book,
    interior_art_for,
    read_book_json,
    saved_listing_inputs,
)
from puzzlebook.listing import ListingInputs
from puzzlebook.puzzles.base import REGISTRY

# Git-ignored; the one place inside the project a preview may write. The owner empties it.
PREVIEWS = "previews"


@dataclass(frozen=True)
class CoverFlags:
    """The cover options as the owner gave them, as `export` takes them. Only a design folder left
    out follows the last export."""

    renderer: str = EDGE
    template: str | None = None
    palette: str = "navy"
    design: Path | None = None
    writer: str | None = None


@dataclass(frozen=True)
class Preview:
    folder: Path
    noart: Path
    art: Path | None  # None when the build would use no art, so there is nothing to compare
    interior_art: InteriorArt | None  # what an opted-in build takes; None without a story pack
    design: CoverDesign | None
    disclosure: dict[str, Answer]  # of the scratch copy, after the exports
    cover_warnings: tuple[str, ...] = ()  # the full cover template's (ADR 0028)


def _design(flags: CoverFlags, last: dict, root: Path, slug: str) -> CoverDesign | None:
    if flags.renderer != EDGE:
        return None
    chosen = flags.design
    cover = last.get("cover")
    name = design_name(cover) if isinstance(cover, dict) else None
    # A book may use a folder not named after it; the last export says which.
    if chosen is None and flags.template is None and name:
        folder = book_assets(root, name)
        if has_cover_design(folder):
            chosen = folder
    return resolve_design(chosen, flags.template, root, slug)


def _check_target(target: Path, root: Path) -> None:
    resolved = target.resolve()
    previews = (root / PREVIEWS).resolve()
    if previews not in resolved.parents:
        for project in (root.resolve(), DEFAULT_CONFIG_PATH.parent.resolve()):
            if resolved.is_relative_to(project):
                raise ValueError(
                    f"--to must be under {previews} or outside the project folder {project}"
                )
    if target.exists() and (not target.is_dir() or any(target.iterdir())):
        raise ValueError(f"{target} is not empty; give a new folder so nothing is overwritten")


def _copy_book_database(source: Path, copy: Path, slug: str) -> None:
    """Checks the book is there before anything is written."""
    if not source.is_file():
        raise ValueError(f"No database at {source}")
    try:
        with closing(sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)) as reading:
            if not reading.execute("SELECT 1 FROM book WHERE slug = ?", (slug,)).fetchone():
                raise ValueError(f"No book with slug {slug!r}")
        copy.parent.mkdir(parents=True, exist_ok=True)
        verdict = copy_database(source, copy)
    except sqlite3.Error as error:
        raise ValueError(f"Cannot copy {source}: {error}") from error
    if verdict != "ok":
        raise ValueError(f"The copy {copy} failed its integrity check: {verdict}")


def preview_book(
    config: Config,
    database: Path,
    root: Path,
    slug: str,
    target: Path | None,
    flags: CoverFlags,
    inputs: ListingInputs | None = None,
    pack_art: Path | None = None,
    now: datetime | None = None,
    case_art: Path | None = None,
) -> Preview:
    """Writes preview.db, out-noart/ and, when the build would use art, out-art/ under `target`,
    by default a new previews/<slug>/<UTC time>/.

    `pack_art` is a folder laid out like assets/interior_art (it holds <pack id>/) and `case_art`
    one laid out like a book's interior folder, so candidates can be seen on the pages before
    they are installed. Each replaces what is installed; neither is merged with it.
    """
    if target is None:
        stamp = (now or datetime.now(UTC)).strftime("%Y%m%d-%H%M%S")
        target = root / PREVIEWS / slug / stamp
    _check_target(target, root)
    if case_art:
        check_case_art_folder(case_art)
    last = read_book_json(root / "out" / slug) or {}
    inputs = inputs or saved_listing_inputs(last)
    if inputs is None:
        raise ValueError(
            f"Book {slug!r} has no readable export to take the listing from; "
            "give --keyword and --related"
        )
    design = _design(flags, last, root, slug)
    cover = CoverChoice(flags.template or "", flags.palette, flags.renderer, design, flags.writer)
    copy = target / "preview.db"
    _copy_book_database(database, copy, slug)

    plugin = REGISTRY["wordsearch"]
    screens = load_screens(DEFAULT_CONFIG_PATH.parent, config.content)
    engine = open_db(copy)
    try:
        with Session(engine) as session:
            book = session.exec(select(Book).where(Book.slug == slug)).one()
            config = book_config(config, book)  # the book's trim and type scale (ADR 0035)
            spec = book_content_spec(config, book, plugin.content_spec)
            if pack_art and not (
                book.story_pack and pack_art_folder(book.story_pack, pack_art).is_dir()
            ):
                raise ValueError(
                    "--pack-art needs a story book and a folder holding <pack id>/ for its pack"
                )
            if case_art and not book.story_pack:
                raise ValueError("--case-art needs a story book")
            # A scratch book folder, with `assets/` beside it as in the project (ADR 0008).
            noart_root, art_root = target / "root-noart" / "book", target / "root-art" / "book"
            noart_root.mkdir(parents=True)
            art = None
            if book.story_pack:
                # Loaded before any export, so art that fails the gate stops here.
                write_opted_in_root(art_root, root, slug, case_art)
                data = book_spec(session, book, spec, config.content, screens, config)
                art = interior_art_for(art_root, book, data, pack_art)

            def export(scratch: Path, folder: Path) -> tuple[Path, tuple[str, ...]]:
                result = export_book(
                    session,
                    book,
                    config,
                    spec,
                    config.content,
                    screens,
                    effective_solutions_per_page(config, plugin.solutions_per_page),
                    cover,
                    inputs,
                    folder,
                    scratch,
                    art_root=pack_art,
                )
                return folder, result.cover_warnings

            # Without art first, so its disclosure.md does not list what the art export records.
            noart, cover_warnings = export(noart_root, target / "out-noart")
            with_art = None
            if art and art.record:
                with_art, cover_warnings = export(art_root, target / "out-art")
            disclosure = book_disclosure(session, book.id)
    finally:
        engine.dispose()
    return Preview(target, noart, with_art, art, design, disclosure, cover_warnings)
