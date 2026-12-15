"""Reads the provenance log. Writing happens only at the two content doors."""

from dataclasses import dataclass

from sqlmodel import Session, select

from puzzlebook.core.models import ContentItem, NameEvent, ProvenanceEvent


@dataclass(frozen=True)
class FirstDraft:
    category: str
    label: str
    source: str | None  # None: the item has no event at all


def book_events(session: Session, book_id: int) -> list[dict]:
    """The whole log for one book, oldest first, as plain data for provenance.json."""
    query = (
        select(ContentItem, ProvenanceEvent)
        .where(ProvenanceEvent.content_item_id == ContentItem.id, ContentItem.book_id == book_id)
        .order_by(ProvenanceEvent.id)
    )
    return [
        {
            "event_id": event.id,
            # A case item shares position numbers with word lists, so the kind tells them apart.
            "item_kind": item.kind,
            "item_position": item.position,
            "item_subtheme": item.subtheme,
            "subtheme_event_id": item.subtheme_event_id,
            "category": item.category,
            "source": event.source,
            "model": event.model,
            "template_id": event.template_id,
            "template_hash": event.template_hash,
            "prompt_hash": event.prompt_hash,
            "prompt": event.prompt,
            "raw_reply": event.raw_reply,
            "diff": event.diff,
            "created_at": event.created_at.isoformat(),
        }
        for item, event in session.exec(query)
    ]


def book_name_events(session: Session, book_id: int) -> list[dict]:
    """The chatbot name events of one book, oldest first, for provenance.json."""
    query = select(NameEvent).where(NameEvent.book_id == book_id).order_by(NameEvent.id)
    return [
        {
            "event_id": event.id,
            "kind": event.kind,
            "source": event.source,
            "model": event.model,
            "template_id": event.template_id,
            "template_hash": event.template_hash,
            "prompt_hash": event.prompt_hash,
            "prompt": event.prompt,
            "raw_reply": event.raw_reply,
            "names": event.names,
            "diff": event.diff,
            "created_at": event.created_at.isoformat(),
        }
        for event in session.exec(query)
    ]


def _name_events_by_id(session: Session, items: list[ContentItem]) -> dict[int, NameEvent]:
    ids = {item.subtheme_event_id for item in items if item.subtheme_event_id is not None}
    if not ids:
        return {}
    query = select(NameEvent).where(NameEvent.id.in_(ids))
    return {event.id: event for event in session.exec(query)}


def name_origins(session: Session, book_id: int) -> dict[int, tuple[str | None, str | None]]:
    """Per list position, for lists whose sub-theme name came from an event: (source, chatbot)."""
    items = list(
        session.exec(
            select(ContentItem).where(
                ContentItem.book_id == book_id, ContentItem.kind == "wordlist"
            )
        )
    )
    events = _name_events_by_id(session, items)
    return {
        item.position: (events[item.subtheme_event_id].source, events[item.subtheme_event_id].model)
        for item in items
        if item.subtheme_event_id in events
    }


def _items_with_first_event(
    session: Session, book_id: int
) -> list[tuple[ContentItem, ProvenanceEvent | None]]:
    """Each item with its earliest event, by id (which only grows), not by clock time."""
    pairs = []
    for item in session.exec(select(ContentItem).where(ContentItem.book_id == book_id)):
        first = session.exec(
            select(ProvenanceEvent)
            .where(ProvenanceEvent.content_item_id == item.id)
            .order_by(ProvenanceEvent.id)
        ).first()
        pairs.append((item, first))
    return pairs


def first_drafts(session: Session, book_id: int) -> list[FirstDraft]:
    """The earliest event per item, plus one text draft per sub-theme name that came from a
    chatbot event (ADR 0012): the name prints as a heading, so it counts even when the words were
    typed by hand or the name was later edited."""
    pairs = _items_with_first_event(session, book_id)
    drafts = [
        FirstDraft(item.category, item.subtheme, first.source if first else None)
        for item, first in pairs
    ]
    events = _name_events_by_id(session, [item for item, _ in pairs])
    for item, _ in pairs:
        if item.subtheme_event_id is not None:
            event = events.get(item.subtheme_event_id)
            label = f"sub-theme name: {item.subtheme}"
            drafts.append(FirstDraft("text", label, event.source if event else None))
    return drafts


def item_origins(session: Session, book_id: int) -> dict[int, tuple[str | None, str | None]]:
    """Per list position: (source, chatbot name) of the first event, for the owner's page."""
    # Word lists only: a case shares position numbers with them (ADR 0019).
    return {
        item.position: (first.source, first.model) if first else (None, None)
        for item, first in _items_with_first_event(session, book_id)
        if item.kind == "wordlist"
    }


def last_chatbot(session: Session) -> str:
    """The writer's name on the newest llm event in any book, to pre-fill the next paste or cover.

    A convenience only: the owner still reports the name, and the field stays editable."""
    name = session.exec(
        select(ProvenanceEvent.model)
        .join(ContentItem, ProvenanceEvent.content_item_id == ContentItem.id)
        .where(ProvenanceEvent.source == "llm", ProvenanceEvent.model.is_not(None))
        # Interior art events name image models, which never write a reply or a cover.
        .where(ContentItem.kind != "interior_art")
        .order_by(ProvenanceEvent.id.desc())
    ).first()
    return name or ""
