"""Choosing a book's story pack (ADR 0019). Not a model door: it saves only the pack id."""

from sqlmodel import Session, select

from puzzlebook.content.store import saved_cases
from puzzlebook.core.models import Book, PublishEvent
from puzzlebook.story import StoryPack, load_pack


def set_story_pack(session: Session, book: Book, pack_id: str, total_puzzles: int) -> StoryPack:
    """Refuses what the pack cannot serve, so the case commands never meet it half way."""
    pack = load_pack(pack_id).pack
    # A pack's wording is a text first draft, so a pack drafted by a model cannot go in a book
    # whose rule is that no model touches it (FR-33).
    if book.human_only and pack.authored_by != "human":
        raise ValueError(
            f"Book {book.slug!r} is human-only, and story pack {pack_id!r} was drafted by a model"
        )
    if total_puzzles % pack.puzzles_per_mystery:
        raise ValueError(
            f"{total_puzzles} puzzles do not divide into mysteries of "
            f"{pack.puzzles_per_mystery}; resize the book first"
        )
    if (
        book.story_pack not in (None, pack_id)
        and saved_cases(session, book.id)
        and not _may_move(session, book, pack)
    ):
        raise ValueError("Cases are already saved under another pack; they would not fit this one")
    book.story_pack = pack_id
    try:
        session.add(book)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return pack


def _may_move(session: Session, book: Book, new: StoryPack) -> bool:
    """A saved book may take a pack that only adds a series character: every saved case still fits
    it (ADR 0029, amendment 2). Never a book that was recorded as submitted to KDP."""
    old = load_pack(book.story_pack).pack
    only_adds_character = old.character is None and new.character is not None
    same_otherwise = old.model_dump(exclude={"id", "character"}) == new.model_dump(
        exclude={"id", "character"}
    )
    submitted = session.exec(select(PublishEvent).where(PublishEvent.book_id == book.id)).first()
    return only_adds_character and same_otherwise and submitted is None
