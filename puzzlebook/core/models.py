"""Book description used by the build (pydantic) and the first stored tables (SQLModel).

Book, ContentItem and ProvenanceEvent came first (slice 2c); schema version 2 adds Niche and
NameEvent (ADR 0011, 0012); version 3 adds ResearchBrief (ADR 0016); version 4 adds
PublishEvent (ADR 0017); version 5 adds Book.story_pack (ADR 0019); version 6 adds Book.trim and
Book.large_print (ADR 0035).
Niche has no code using it until Phase 4 step 6. The other entities in
ARCHITECTURE section 5 arrive with the slices that need them.
"""

from datetime import UTC, date, datetime
from typing import Any

from pydantic import BaseModel, Field
from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, UniqueConstraint, text
from sqlmodel import Field as ColumnField
from sqlmodel import SQLModel

from puzzlebook.core.story_shape import StoryShape


def _now() -> datetime:
    return datetime.now(UTC)


class Book(SQLModel, table=True):
    id: int | None = ColumnField(default=None, primary_key=True)
    slug: str = ColumnField(unique=True, index=True)
    title: str
    author: str
    theme: str
    seed: int
    page_count: int
    grid_size: int = 15
    # FR-33: a human-only book never gets a prompt and never takes a pasted reply.
    human_only: bool = False
    niche_id: int | None = ColumnField(default=None, foreign_key="niche.id")
    created_at: datetime = ColumnField(default_factory=_now)
    # Id of the story pack (ADR 0019), for example "cruise.v1"; NULL for a plain word search book.
    # Last in the table, because ALTER TABLE ADD COLUMN can only append.
    story_pack: str | None = None
    # ADR 0035: a key of config `layout.trims`, or NULL for the default trim. Set at creation only.
    trim: str | None = None
    # The column has a DEFAULT, as the migration's ALTER TABLE must give one, so both paths agree.
    large_print: bool = ColumnField(
        default=False, sa_column=Column(Boolean, nullable=False, server_default=text("0"))
    )


class ContentItem(SQLModel, table=True):
    # A sub-theme is saved once per book; the fix for a bad list is an edit, not a second paste.
    __table_args__ = (UniqueConstraint("book_id", "subtheme_key"),)

    id: int | None = ColumnField(default=None, primary_key=True)
    book_id: int = ColumnField(foreign_key="book.id", index=True)
    kind: str = "wordlist"  # "wordlist", or "case" (ADR 0019): one per mystery plus the finale
    category: str = "text"  # the KDP disclosure category: text, images or translations
    position: int  # puzzle order in the book; for a case, the mystery number (0 = the finale)
    subtheme: str
    subtheme_key: str  # case- and space-folded subtheme, for the uniqueness rule
    # Display forms, e.g. "CANDY CANE"; a case holds a JSON object instead.
    value: list[str] | dict[str, Any] = ColumnField(sa_column=Column(JSON))
    # The chatbot name event that gave this list its sub-theme. NULL on a v1 row: no separate name
    # event, so the list's own provenance event decides the disclosure, as before.
    subtheme_event_id: int | None = ColumnField(default=None, foreign_key="nameevent.id")


class ProvenanceEvent(SQLModel, table=True):
    """Append-only: db.py adds triggers that refuse UPDATE and DELETE."""

    id: int | None = ColumnField(default=None, primary_key=True)
    content_item_id: int = ColumnField(foreign_key="contentitem.id", index=True)
    source: str  # "llm" or "human"; algorithm and stock arrive with images and grids
    model: str | None = None  # the chatbot name the owner reports; the app cannot verify it
    template_id: str | None = None
    template_hash: str | None = None
    prompt_hash: str | None = None
    prompt: str | None = None
    raw_reply: str | None = None
    diff: dict[str, Any] | None = ColumnField(
        default=None, sa_column=Column(JSON(none_as_null=True))
    )
    created_at: datetime = ColumnField(default_factory=_now)


class NameEvent(SQLModel, table=True):
    """Append-only, like ProvenanceEvent: db.py adds triggers that refuse UPDATE and DELETE.

    One pasted reply of suggested names. `names` holds them after the owner's review; `diff` keeps
    what the chatbot suggested against what was accepted."""

    id: int | None = ColumnField(default=None, primary_key=True)
    kind: str  # "subthemes" now; "niches" with Phase 4 step 6
    book_id: int | None = ColumnField(default=None, foreign_key="book.id", index=True)
    source: str = "llm"
    model: str | None = None  # the chatbot name the owner reports; the app cannot verify it
    template_id: str | None = None
    template_hash: str | None = None
    prompt_hash: str | None = None
    prompt: str | None = None
    raw_reply: str | None = None
    names: list[str] = ColumnField(sa_column=Column(JSON))
    diff: dict[str, Any] | None = ColumnField(
        default=None, sa_column=Column(JSON(none_as_null=True))
    )
    created_at: datetime = ColumnField(default_factory=_now)


class ResearchBrief(SQLModel, table=True):
    """Append-only, like ProvenanceEvent: db.py adds triggers that refuse UPDATE and DELETE.

    What Claude Code searched and the vocabulary it took, saved before a book's first prompt
    (ADR 0013, 0016). A correction is a new row; the latest row is the one in force."""

    id: int | None = ColumnField(default=None, primary_key=True)
    book_id: int = ColumnField(foreign_key="book.id", index=True)
    queries: list[str] = ColumnField(sa_column=Column(JSON))
    sources: list[str] = ColumnField(sa_column=Column(JSON))
    accessed_on: str  # ISO date the pages were read
    vocabulary: list[str] = ColumnField(sa_column=Column(JSON))
    model: str | None = None  # the writer's self-reported name; the app cannot verify it
    created_at: datetime = ColumnField(default_factory=_now)


class PublishEvent(SQLModel, table=True):
    """Append-only, like ProvenanceEvent: db.py adds triggers that refuse UPDATE and DELETE.

    The owner submitted this book to KDP in this format on this UTC date (ADR 0017). That is
    what uses a weekly slot. Adding the ASIN later or fixing the date is a new row; the latest
    row for a (book, format) is the one in force."""

    id: int | None = ColumnField(default=None, primary_key=True)
    book_id: int = ColumnField(foreign_key="book.id", index=True)
    format: str
    published_on: date
    asin: str | None = None
    created_at: datetime = ColumnField(default_factory=_now)


class Niche(SQLModel, table=True):
    """Stored from schema version 2; nothing reads or writes it before Phase 4 step 6."""

    id: int | None = ColumnField(default=None, primary_key=True)
    keyword: str
    keyword_key: str = ColumnField(unique=True)  # case- and space-folded keyword
    puzzle_type: str = "wordsearch"
    related_term_a: str | None = None
    related_term_b: str | None = None
    status: str = "idea"  # idea, building, ready, published
    # use_alter: the tables reference each other (book, niche, nameevent), so SQLAlchemy needs to
    # know which link may be added after the tables exist.
    first_event_id: int | None = ColumnField(
        default=None,
        sa_column=Column(
            Integer, ForeignKey("nameevent.id", use_alter=True, name="fk_niche_first_event")
        ),
    )
    book_searches: int | None = None  # signals the owner collects by hand (ADR 0008)
    book_grade: str | None = None
    amazon_result_count: int | None = None
    signals: dict[str, Any] | None = ColumnField(
        default=None, sa_column=Column(JSON(none_as_null=True))
    )  # imported free signals, validated at the boundary; carries its own schema number
    created_at: datetime = ColumnField(default_factory=_now)


class PuzzleContent(BaseModel):
    subtheme: str
    words: list[str]
    # Case file puzzles only (ADR 0019): the build hands the plugin the whole content.
    missing_word: str | None = None
    clue: str | None = None


class BookSpec(BaseModel):
    title: str
    author: str
    copyright_text: str | None = None  # defaults to "Copyright (c) <author>" at render time
    seed: int
    page_count: int
    type_id: str = "wordsearch"  # Phase 1 has one section; multi-section books are Phase 6
    params: dict[str, Any] = Field(default_factory=dict)
    puzzles: list[PuzzleContent]
    story: StoryShape | None = None  # set for a story book; `page_count` is then the printed total
    # The story pack's family ("cruise"), which picks the props of a story book's desk scene. Not
    # stored: the build derives it from the pack id, so the stored formats do not change.
    scene_theme: str | None = None
