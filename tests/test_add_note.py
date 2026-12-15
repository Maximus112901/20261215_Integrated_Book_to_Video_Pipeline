import pytest

from app_20261215_integrated_book_to_video_pipeline.adapters.in_memory_note_repository import (
    InMemoryNoteRepository,
)
from app_20261215_integrated_book_to_video_pipeline.application.add_note import AddNote


def test_add_note_stores_it():
    repository = InMemoryNoteRepository()
    AddNote(notes=repository).execute("Title", "Body")
    assert [note.title for note in repository.list_all()] == ["Title"]


def test_add_note_rejects_blank_title():
    with pytest.raises(ValueError):
        AddNote(notes=InMemoryNoteRepository()).execute("  ")
