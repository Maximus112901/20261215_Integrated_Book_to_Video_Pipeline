"""A scene is one chapter of the video: what the owner reviews and asks to change."""

import re
from dataclasses import dataclass

from kdp_longform.domain.episode_plan import EpisodePlan


@dataclass(frozen=True)
class Scene:
    number: int  # from 1, in video order
    title: str  # the chapter title
    first_frame: int
    frames: int
    fps: int

    @property
    def start_s(self) -> float:
        return self.first_frame / self.fps

    @property
    def end_s(self) -> float:
        return (self.first_frame + self.frames) / self.fps

    @property
    def file_name(self) -> str:
        slug = re.sub(r"[^a-z0-9]+", "-", self.title.casefold()).strip("-") or "scene"
        return f"{self.number:02d}-{slug}.mp4"

    def holds(self, time_s: float) -> bool:
        """Half a frame of slack: a time sits on a frame, but as a float it may fall short."""
        return self.first_frame <= time_s * self.fps + 0.5 < self.first_frame + self.frames


def scenes_of(plan: EpisodePlan) -> tuple[Scene, ...]:
    """Every chapter with its span. The last one runs to the end of the video."""
    starts = [round(chapter.start_s * plan.fps) for chapter in plan.chapters]
    ends = [*starts[1:], plan.total_frames]
    return tuple(
        Scene(number, chapter.title, first, end - first, plan.fps)
        for number, (chapter, first, end) in enumerate(
            zip(plan.chapters, starts, ends, strict=True), start=1
        )
    )
