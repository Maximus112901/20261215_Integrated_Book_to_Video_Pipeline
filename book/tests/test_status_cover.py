"""`status` and the cover: a changed or unloadable cover makes an Edge export out of date."""

import json
import shutil
from datetime import UTC, datetime

import pytest
from sqlmodel import Session, select
from test_interior_art import _export_cruise, _opt_in, _pack_art
from test_narrative_pages import _save_narrative_book
from test_story_pages import CONFIG, SOLUTIONS

from puzzlebook.compliance import record_published
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book
from puzzlebook.design import cover_fingerprint, interior_art, load_design, load_template
from puzzlebook.stage import EXPORT_CURRENT, EXPORT_STALE, book_stage


@pytest.fixture
def exported(tmp_path, monkeypatch):
    """An exported story book, with pack art it has not opted into."""
    _pack_art(tmp_path / "art", ("rope", "tool"))
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "art")
    engine = open_db(_save_narrative_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        out = tmp_path / "out"
        _export_cruise(session, book, out, tmp_path)

        def stage():
            return book_stage(session, book, CONFIG, SOLUTIONS, out, tmp_path)

        yield session, book, out, stage
    engine.dispose()


def _record_design_cover(tmp_path, out):
    """Rewrite the saved cover as an Edge design export would; Edge itself is not run."""
    folder = tmp_path.parent / "assets" / "books" / "cruise"
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "design.toml").write_text('template = "pop"\npalette = "navy"\n', encoding="utf-8")
    design = load_design(folder)
    saved = json.loads((out / "book.json").read_text(encoding="utf-8"))
    saved["cover"] = {
        "renderer": "edge",
        "template": "pop",
        "design": "cruise",
        "design_hash": design.design_hash,
        "fingerprint": cover_fingerprint(load_template("pop"), design),
    }
    (out / "book.json").write_text(json.dumps(saved), encoding="utf-8")
    return folder


def test_a_changed_or_missing_design_makes_the_export_stale(tmp_path, exported):
    session, book, out, stage = exported
    folder = _record_design_cover(tmp_path, out)
    current = stage()
    assert current.name == "ready to upload" and current.export == EXPORT_CURRENT
    assert current.cover_cause is None

    (folder / "design.toml").write_text('template = "pop"\npalette = "slate"\n', encoding="utf-8")
    changed = stage()
    assert changed.name == "ready to export" and changed.export == EXPORT_STALE
    assert changed.cover_cause == "assets/books/cruise changed since the export"

    shutil.rmtree(folder)
    gone = stage()
    assert gone.name == "cover unusable" and gone.export == EXPORT_STALE
    assert "no longer loads" in gone.cover_cause and "\n" not in gone.cover_cause

    record_published(session, book, "paperback", datetime.now(UTC).date(), None, CONFIG.kdp.quota)
    published = stage()
    assert published.name == "published" and published.export == EXPORT_STALE
    assert published.note is None


def test_a_changed_template_is_named_and_a_reportlab_cover_is_not_compared(tmp_path, exported):
    _, _, out, stage = exported
    assert stage().export == EXPORT_CURRENT and stage().cover_cause is None
    saved = json.loads((out / "book.json").read_text(encoding="utf-8"))
    saved["cover"] = {"renderer": "edge", "template": "pop", "fingerprint": "0" * 64}
    (out / "book.json").write_text(json.dumps(saved), encoding="utf-8")
    assert stage().cover_cause == "the pop cover template changed since the export"


def test_pack_art_the_book_has_not_opted_into_is_a_note_only(tmp_path, exported):
    _, _, _, stage = exported
    before = stage()
    assert before.name == "ready to upload" and before.export == EXPORT_CURRENT
    assert before.note.startswith("pack cruise.v3 has tag art for 2 of this book's tags")

    _opt_in(tmp_path)
    assert stage().note is None


@pytest.fixture
def tmp_path(tmp_path):
    """A scratch book folder. Its parent holds `assets/`, as in the project (ADR 0008)."""
    book = tmp_path / "book"
    book.mkdir()
    return book
