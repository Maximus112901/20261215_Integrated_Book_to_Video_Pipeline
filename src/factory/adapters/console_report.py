"""The lines that `factory sync` prints about its result."""

from factory.domain.sync import ImportOutcome, SyncReport, WriteOutcome

_WRITE = {
    WriteOutcome.WRITTEN: "packs written",
    WriteOutcome.HELD: "packs written, at least one case HELD (see the lines above)",
    WriteOutcome.FAILED: "no pack written",
}
_IMPORT = {
    ImportOutcome.IMPORTED: "the video project has the new files",
    ImportOutcome.UNCHANGED: "the video project already had these files",
    ImportOutcome.FAILED: "the import failed",
    ImportOutcome.SKIPPED: "the import was skipped",
}


def describe(report: SyncReport) -> list[str]:
    return [
        f"sync {report.slug}: {_WRITE[report.write]}; {_IMPORT[report.imported]}.",
        f"exit status {report.exit_status}",
    ]
