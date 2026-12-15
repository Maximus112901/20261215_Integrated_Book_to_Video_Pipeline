"""Sample gateway implementing the NoteRepository port in memory."""

from app_20261215_integrated_book_to_video_pipeline.domain.note import Note


class InMemoryNoteRepository:
    def __init__(self) -> None:
        self._notes: list[Note] = []

    def add(self, note: Note) -> None:
        self._notes.append(note)

    def list_all(self) -> list[Note]:
        return list(self._notes)
