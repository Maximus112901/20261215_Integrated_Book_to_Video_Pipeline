"""The lines that `factory sync` prints about its result."""

from factory.domain.stages import StageResult, StageState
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


_NEXT = {
    StageState.MISSING: "make it",
    StageState.STALE: "make it again: a file before it changed",
    StageState.DONE: "nothing to do",
}


def describe_stages(slug: str, results: list[StageResult]) -> list[str]:
    lines = [f"stages of {slug}:"]
    lines += [f"  {item.name:<8}{item.state.value:<9}{_NEXT[item.state]}" for item in results]
    lines.append("  Uploads to KDP and YouTube are the owner's and leave no file here.")
    return lines
