"""What `factory sync` can report, and the exit status that each result means."""

from dataclasses import dataclass
from enum import Enum

OK_STATUS = 0
FAILED_STATUS = 1
# Some case packs were written and at least one case was held back (ADR 0002). It is an error
# status so that a script or the owner cannot miss it, but the good packs are written and imported.
HELD_STATUS = 3


class WriteOutcome(Enum):
    WRITTEN = "written"
    HELD = "held"
    FAILED = "failed"


class ImportOutcome(Enum):
    IMPORTED = "imported"
    UNCHANGED = "unchanged"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass(frozen=True)
class SyncReport:
    slug: str
    write: WriteOutcome
    imported: ImportOutcome

    @property
    def exit_status(self) -> int:
        if self.write is WriteOutcome.FAILED or self.imported is ImportOutcome.FAILED:
            return FAILED_STATUS
        return HELD_STATUS if self.write is WriteOutcome.HELD else OK_STATUS
