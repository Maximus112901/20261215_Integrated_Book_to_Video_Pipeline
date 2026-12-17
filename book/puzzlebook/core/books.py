"""The one door for creating a book, so the web page and the CLI refuse the same things.

The slug becomes a folder name under out/, so it is limited to characters that cannot climb out.
"""

import re
import unicodedata
from dataclasses import replace

from sqlmodel import Session, select

from puzzlebook.config import Config
from puzzlebook.core.layout import (
    effective_solutions_per_page,
    max_puzzles,
    notes_pages,
    pages_for,
)
from puzzlebook.core.models import Book

SLUG = re.compile(r"^[a-z0-9][a-z0-9_-]{0,59}$")
MAX_SLUG = 60
# Windows device names cannot be used as a folder name, with or without an extension (Microsoft
# Learn, "Naming Files, Paths, and Namespaces", opened 2026-11-18). A slug cannot hold a dot or
# the superscript digits, so these are the only forms that can occur.
RESERVED_SLUGS = frozenset(
    {"con", "prn", "aux", "nul"}
    | {f"com{digit}" for digit in range(1, 10)}
    | {f"lpt{digit}" for digit in range(1, 10)}
)
_NOT_SLUG_CHARS = re.compile(r"[^a-z0-9]+")


def valid_slug(slug: str) -> bool:
    return bool(SLUG.match(slug)) and slug not in RESERVED_SLUGS


def slugify(title: str) -> str:
    """Lowercase, accents removed, every other run of characters becomes one underscore."""
    plain = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode()
    slug = _NOT_SLUG_CHARS.sub("_", plain.lower()).strip("_")[:MAX_SLUG].strip("_")
    return slug or "book"


def suggest_slug(session: Session, title: str) -> str:
    """The slugified title, or the first `_2`, `_3`... variant that is free and not reserved."""
    base = slugify(title)
    candidate, number = base, 1
    while (
        candidate in RESERVED_SLUGS
        or session.exec(select(Book).where(Book.slug == candidate)).first()
    ):
        number += 1
        suffix = f"_{number}"
        candidate = base[: MAX_SLUG - len(suffix)].rstrip("_") + suffix
    return candidate


# SQLite stores integers in 64 bits signed; a larger seed would crash on commit.
MAX_SEED = 2**63 - 1
MAX_PUZZLES = 400  # far above any KDP-sized book; stops a typo from asking for a huge page count


def create_book(
    session: Session,
    config: Config,
    *,
    slug: str,
    title: str,
    author: str,
    theme: str,
    seed: int,
    puzzles: int,
    solutions_per_page: int,
    grid_size: int,
    min_grid_size: int,
    human_only: bool = False,
    niche_id: int | None = None,
    trim: str | None = None,
    large_print: bool = False,
) -> Book:
    """Validate and save a book. Raises ValueError with a message fit to show the owner.

    `min_grid_size` and `solutions_per_page` come from the puzzle plugin (core never imports one).
    The page count is derived from the puzzle count, so a book is never created far larger than
    its lists can fill.
    Page limits come from config.toml via the gutter rule, never from constants here.
    """
    if not all(value.strip() for value in (title, author, theme)):
        raise ValueError("Title, author and theme are all needed.")
    slug = slug.strip() or suggest_slug(session, title)
    if not SLUG.match(slug):
        raise ValueError(
            "The slug uses lowercase letters, digits, underscores and hyphens only (max 60)."
        )
    if slug in RESERVED_SLUGS:
        raise ValueError(f"{slug!r} is a reserved Windows name; pick another slug.")
    if session.exec(select(Book).where(Book.slug == slug)).first():
        raise ValueError(f"A book with the slug {slug!r} already exists.")
    if not 0 <= seed <= MAX_SEED:
        raise ValueError(f"The seed must be between 0 and {MAX_SEED}.")
    # Resolved first, so an unknown trim is refused before anything is saved, and the page count
    # uses the large print solution layout (one per page) when the book asks for it.
    resolved = config.for_book(trim, large_print)
    if large_print:
        trim = trim or resolved.layout.large_print.trim
    solutions_per_page = effective_solutions_per_page(resolved, solutions_per_page)
    pages = _pages_for_target(resolved, puzzles, solutions_per_page)
    if grid_size < min_grid_size:
        raise ValueError(f"The grid must be at least {min_grid_size} cells wide.")
    book = Book(
        slug=slug,
        title=title.strip(),
        author=author.strip(),
        theme=theme.strip(),
        seed=seed,
        page_count=pages,
        grid_size=grid_size,
        human_only=human_only,
        niche_id=niche_id,
        trim=trim,
        large_print=large_print,
    )
    session.add(book)
    session.commit()
    return book


def book_config(config: Config, book: Book) -> Config:
    """The config this book builds with (ADR 0035): its trim and, for large print, its type scale.

    Every place that builds or measures a book calls this once and passes the result on, so no
    reader of `config.layout` needs to know about trims."""
    return config.for_book(book.trim, book.large_print)


def book_content_spec(config: Config, book: Book, spec):
    """A plugin's content spec with this book's words per puzzle (ADR 0035)."""
    count = book_config(config, book).layout.words_per_puzzle
    return spec if count is None else replace(spec, per_puzzle=count)


def link_niche(session: Session, book: Book, niche_id: int) -> Book:
    """Record which researched niche a book came from. It is never printed, so unlike a title it
    does not make an export stale. The caller refuses a submitted book, to keep the record true."""
    book.niche_id = niche_id
    session.add(book)
    session.commit()
    return book


def update_book_details(
    session: Session, book: Book, *, title: str | None = None, author: str | None = None
) -> Book:
    """Change the title or author through the same checks as `create_book`.

    This is the door for a fix that used to need raw SQL on the database. The caller refuses a
    published book, because the listing already sent to KDP would no longer match it.
    """
    if title is None and author is None:
        raise ValueError("Give --title, --author or both.")
    new_title = book.title if title is None else title.strip()
    new_author = book.author if author is None else author.strip()
    if not new_title or not new_author:
        raise ValueError("Title and author cannot be empty.")
    book.title, book.author = new_title, new_author
    try:
        session.add(book)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return book


def _pages_for_target(config: Config, puzzles: int, solutions_per_page: int) -> int:
    if not 1 <= puzzles <= MAX_PUZZLES:
        raise ValueError(f"The number of puzzles must be between 1 and {MAX_PUZZLES}.")
    pages = pages_for(puzzles, solutions_per_page)
    config.kdp.gutter_minimum(pages)  # raises if config.toml has no rule for this many pages
    return pages


def resize_book(
    session: Session,
    config: Config,
    book: Book,
    *,
    puzzles: int,
    solutions_per_page: int,
    saved_lists: int,
) -> Book:
    """Change the target puzzle count. Refuses a target below the lists already saved."""
    if puzzles < saved_lists:
        raise ValueError(f"{saved_lists} lists are already saved; the target cannot be below that.")
    book.page_count = _pages_for_target(config, puzzles, solutions_per_page)
    session.add(book)
    session.commit()
    return book


def book_fill(page_count: int, solutions_per_page: int, saved_lists: int, config: Config) -> dict:
    """Numbers for the gauge: capacity, missing lists, blank pages, spine text. Pure."""
    # Capacity is the most puzzles the page total holds; for a book made by `create_book`
    # this equals the target, because the total was the smallest even number that fit.
    capacity = max_puzzles(page_count, solutions_per_page)
    blank = notes_pages(saved_lists, solutions_per_page, page_count)
    return {
        "capacity": capacity,
        "saved": saved_lists,
        "missing": max(0, capacity - saved_lists),
        "notes_pages": blank,
        "spine_text": page_count >= config.kdp.cover.spine_text_min_pages,
        "spine_text_min_pages": config.kdp.cover.spine_text_min_pages,
    }
