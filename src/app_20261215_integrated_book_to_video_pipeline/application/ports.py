"""Ports: interfaces the use cases need from the outside world.

They live in this layer so the dependency points inward: adapters implement them.
"""

from typing import Protocol

from app_20261215_integrated_book_to_video_pipeline.domain.note import Note


class NoteRepository(Protocol):
    def add(self, note: Note) -> None: ...

    def list_all(self) -> list[Note]: ...
