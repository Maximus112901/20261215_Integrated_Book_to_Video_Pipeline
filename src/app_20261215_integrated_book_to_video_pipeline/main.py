"""Composition root: the one place that knows every layer and wires concrete classes together."""

from app_20261215_integrated_book_to_video_pipeline.adapters.in_memory_note_repository import (
    InMemoryNoteRepository,
)
from app_20261215_integrated_book_to_video_pipeline.application.add_note import AddNote


def main() -> None:
    use_case = AddNote(notes=InMemoryNoteRepository())
    note = use_case.execute("Hello", "Replace this with your entry point.")
    print(f"Added note: {note.title}")


if __name__ == "__main__":
    main()
