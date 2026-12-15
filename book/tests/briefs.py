"""A valid research brief for tests: no prompt is made for a book without one (ADR 0016)."""

import json
from pathlib import Path

from sqlmodel import Session, select

from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ResearchBrief

VOCABULARY = [
    "trowel",
    "compost",
    "seedling",
    "mulch",
    "pruning shears",
    "watering can",
    "raised bed",
    "wheelbarrow",
    "greenhouse",
    "trellis",
    "perennial",
    "topsoil",
]
SOURCES = [
    "https://example.org/gardening/basics",
    "https://example.com/tools",
    "https://example.net/glossary",
]


def brief_data(**overrides) -> dict:
    data = {
        "queries": ["garden word search vocabulary"],
        "sources": SOURCES,
        "accessed_on": "2026-11-21",
        "vocabulary": VOCABULARY,
    }
    return {**data, **overrides}


def brief_json(**overrides) -> str:
    return json.dumps(brief_data(**overrides))


def add_brief(session: Session, book: Book) -> ResearchBrief:
    brief = ResearchBrief(book_id=book.id, model="Test", **brief_data())
    session.add(brief)
    session.commit()
    return brief


def add_brief_to_file(database: Path, slug: str) -> None:
    """For tests that drive the CLI or the web page and hold no session of their own."""
    engine = open_db(database)
    with Session(engine) as session:
        add_brief(session, session.exec(select(Book).where(Book.slug == slug)).one())
    engine.dispose()
