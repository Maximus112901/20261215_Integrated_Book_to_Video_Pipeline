"""Sample use case. Replace with your project's first real use case."""

from dataclasses import dataclass

from app_20261215_integrated_book_to_video_pipeline.application.ports import NoteRepository
from app_20261215_integrated_book_to_video_pipeline.domain.note import Note


@dataclass
class AddNote:
    notes: NoteRepository

    def execute(self, title: str, body: str = "") -> Note:
        note = Note(title=title, body=body)
        self.notes.add(note)
        return note
