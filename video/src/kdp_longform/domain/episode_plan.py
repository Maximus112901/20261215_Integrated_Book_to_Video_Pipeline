"""An episode as an ordered list of segments with exact frame counts, plus its chapters."""

import math
from dataclasses import dataclass

from kdp_longform.domain.case_round import CaseRoundPlan
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.character_scene import CharacterScenePlan
from kdp_longform.domain.cold_open_plan import PovColdOpenPlan
from kdp_longform.domain.coordinate_round import CoordinateRoundPlan
from kdp_longform.domain.moment import Moment
from kdp_longform.domain.narration import Cue, SoundEvent
from kdp_longform.domain.round_plan import RoundPlan


@dataclass(frozen=True)
class SegmentSpec:
    """One clip. `kind` says which drawing code makes it. Duration is a whole number of frames."""

    index: int
    # "bumper", "round", "case_round", "coordinate_round", "case_screen", "character_scene",
    # "pov_cold_open" or "moment"
    kind: str
    frames: int
    title: str
    text: str = ""  # bumper line
    round_plan: RoundPlan | CaseRoundPlan | CoordinateRoundPlan | CaseScreenPlan | None = None
    start_frame: int = 0  # first frame of the round this part draws
    scene: CharacterScenePlan | None = None  # for kind "character_scene"
    art_index: int = 0  # which scene of the book's art this segment draws, when there is art
    backdrop: int = 0  # which backdrop of the case: 0 the opening, else the video puzzle number
    pov_cold_open: PovColdOpenPlan | None = None  # for kind "pov_cold_open" (ADR 0023)
    moment: Moment | None = None  # for kind "moment" (ADR 0011)


def whole_frames(seconds: float, fps: int) -> int:
    return max(1, math.ceil(seconds * fps))


def round_parts(
    first_index: int,
    kind: str,
    title: str,
    plan: RoundPlan | CaseRoundPlan | CoordinateRoundPlan | CaseScreenPlan,
    fps: int,
    max_segment_s: float,
) -> list[SegmentSpec]:
    """One round or screen cut into parts. A plan is a pure function of time, so parts join."""
    total = whole_frames(plan.duration_s, fps)
    count = max(1, math.ceil(total / (max_segment_s * fps)))
    parts = []
    for part in range(count):
        first, last = total * part // count, total * (part + 1) // count
        parts.append(SegmentSpec(first_index + part, kind, last - first, title, "", plan, first))
    return parts


@dataclass(frozen=True)
class Chapter:
    start_s: float
    title: str


@dataclass(frozen=True)
class EpisodePlan:
    segments: tuple[SegmentSpec, ...]
    chapters: tuple[Chapter, ...]
    fps: int
    cues: tuple[Cue, ...] = ()  # spoken lines, in time order
    sounds: tuple[SoundEvent, ...] = ()  # foley, in time order

    @property
    def total_frames(self) -> int:
        return sum(segment.frames for segment in self.segments)

    @property
    def duration_s(self) -> float:
        return self.total_frames / self.fps
