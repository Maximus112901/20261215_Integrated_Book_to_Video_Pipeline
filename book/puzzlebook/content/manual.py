"""The hand-typed door (FR-33) and later edits. Every event written here is source="human".

Nothing here can set or change an item's source, and a pasted chatbot reply never comes through
this module (that is llm.py), so the two doors stay separate (ARCHITECTURE section 7).
"""

from sqlmodel import Session

from puzzlebook.config import ContentRules
from puzzlebook.content.store import (
    fold_name,
    name_event_for,
    next_position,
    saved_items,
    split_by_conflicts,
)
from puzzlebook.content.wordlists import Screen, to_entry, validate_puzzle_list
from puzzlebook.core.models import Book, ContentItem, ProvenanceEvent
from puzzlebook.puzzles.base import ContentSpec


def _checked_entries(
    words: list[str],
    others: list[ContentItem],
    subtheme: str,
    book: Book,
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen] | None,
):
    entries = [to_entry(word) for word in words]
    problems = validate_puzzle_list(entries, spec, book.grid_size, screens)
    if not problems:
        _, rejected = split_by_conflicts(others, [(subtheme, entries)], rules)
        problems = list(rejected.values())
    if problems:
        raise ValueError("; ".join(problems))
    return entries


def save_typed_list(
    session: Session,
    book: Book,
    subtheme: str,
    words: list[str],
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> ContentItem:
    subtheme = subtheme.strip()
    if not subtheme or len(subtheme.splitlines()) != 1:
        raise ValueError("The sub-theme must be one non-empty line")
    items = saved_items(session, book.id)
    entries = _checked_entries(words, items, subtheme, book, spec, rules, screens)
    item = ContentItem(
        book_id=book.id,
        position=next_position(items),
        subtheme=subtheme,
        subtheme_key=fold_name(subtheme),
        value=[entry.display for entry in entries],
        subtheme_event_id=name_event_for(session, book.id, subtheme),
    )
    try:
        session.add(item)
        session.flush()
        session.add(ProvenanceEvent(content_item_id=item.id, source="human"))
        session.commit()
    except Exception:
        session.rollback()
        raise
    return item


def edit_list(
    session: Session,
    book: Book,
    position: int,
    words: list[str],
    spec: ContentSpec,
    rules: ContentRules,
    screens: list[Screen] | None = None,
) -> ContentItem:
    """Replaces a list. The first event of the item is untouched, so an edit never changes
    what the disclosure sees as the first draft."""
    items = saved_items(session, book.id)
    item = next((candidate for candidate in items if candidate.position == position), None)
    if item is None:
        raise ValueError(f"No list at position {position} in book {book.slug!r}")
    others = [candidate for candidate in items if candidate.id != item.id]
    entries = _checked_entries(words, others, item.subtheme, book, spec, rules, screens)
    new_value = [entry.display for entry in entries]
    removed = [word for word in item.value if word not in new_value]
    added = [word for word in new_value if word not in item.value]
    if new_value == item.value:
        raise ValueError("The list is unchanged")
    try:
        item.value = new_value  # assigned, not mutated, so SQLAlchemy sees the change
        session.add(item)
        session.add(
            ProvenanceEvent(
                content_item_id=item.id, source="human", diff={"removed": removed, "added": added}
            )
        )
        session.commit()
    except Exception:
        session.rollback()
        raise
    return item
