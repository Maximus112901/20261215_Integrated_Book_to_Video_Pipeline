"""Choosing a book's story pack (ADR 0019). Not a model door: it saves only the pack id."""

from sqlmodel import Session

from puzzlebook.content.store import saved_cases
from puzzlebook.core.models import Book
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
    if book.story_pack not in (None, pack_id) and saved_cases(session, book.id):
        raise ValueError("Cases are already saved under another pack; they would not fit this one")
    book.story_pack = pack_id
    try:
        session.add(book)
        session.commit()
    except Exception:
        session.rollback()
        raise
    return pack
