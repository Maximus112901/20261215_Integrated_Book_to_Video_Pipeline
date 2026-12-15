"""Report which stages of a book are done, stale or missing."""

from typing import Protocol

from factory.domain.stages import STAGES, StageResult, judge_stages


class StageFiles(Protocol):
    def newest_modified(self, patterns: tuple[str, ...]) -> float | None:
        """The newest modified time of the files that match, or None when none match."""
        ...


def stage_status(slug: str, files: StageFiles, flow: str | None = None) -> list[StageResult]:
    newest = {
        spec.name: files.newest_modified(
            tuple(pattern.format(slug=slug) for pattern in spec.patterns)
        )
        for spec in STAGES
    }
    results = judge_stages(STAGES, newest)
    return [result for result in results if flow is None or result.flow == flow]
