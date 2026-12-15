"""Write the video packs of a book, then import them: the one step that replaces two commands."""

from factory.application.ports import PackImporter, PackWriter
from factory.domain.sync import ImportOutcome, SyncReport, WriteOutcome


def sync_book(slug: str, writer: PackWriter, importer: PackImporter) -> SyncReport:
    """A failed write stops the import. A held case does not: the packs that were written are
    imported, and the report still carries the held status."""
    written = writer.write(slug)
    if written is WriteOutcome.FAILED:
        return SyncReport(slug, written, ImportOutcome.SKIPPED)
    return SyncReport(slug, written, importer.import_book(slug))
