"""What `sync` needs from the two projects. The infrastructure layer implements both."""

from typing import Protocol

from factory.domain.sync import ImportOutcome, WriteOutcome


class PackWriter(Protocol):
    def write(self, slug: str) -> WriteOutcome:
        """Write the video packs of a book. Files with the same bytes stay as they are."""
        ...


class PackImporter(Protocol):
    def import_book(self, slug: str) -> ImportOutcome:
        """Copy the packs into the video project, only when they differ from what it holds."""
        ...
