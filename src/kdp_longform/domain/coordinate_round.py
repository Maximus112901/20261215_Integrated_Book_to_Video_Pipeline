"""One coordinate round as a timeline: name a word, the viewer says where it is, the answer shows.

The answer is the pack's placement of the word, so it can never be wrong. Pure functions of time.
"""

import dataclasses
from dataclasses import dataclass

from kdp_longform.domain.book import Grid, Placement
from kdp_longform.domain.camera import CameraPose
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.settings import CaseRoundSettings

# One name for each of the 8 directions a word can run: (row step, column step).
DIRECTIONS = {
    (0, 1): "right",
    (0, -1): "left",
    (1, 0): "down",
    (-1, 0): "up",
    (1, 1): "down and right",
    (1, -1): "down and left",
    (-1, 1): "up and right",
    (-1, -1): "up and left",
}


def direction_name(placement: Placement) -> str:
    return DIRECTIONS[(placement.dr, placement.dc)]


def answer_text(placement: Placement) -> str:
    """Rows and columns count from 1, as the numbers along the board's edges do."""
    return (
        f"Row {placement.row + 1} · Column {placement.col + 1} · reads {direction_name(placement)}"
    )


@dataclass(frozen=True)
class CoordinateRoundPlan:
    grid: Grid
    target: Placement
    title: str
    subtitle: str
    prompt_s: float
    countdown_s: float
    reveal_s: float  # may be longer than the profile's value when the host line needs it
    sweep_s: float
    low_s: float  # the clock warns in the last part of the countdown

    @property
    def found_s(self) -> float:
        return self.prompt_s + self.countdown_s

    @property
    def duration_s(self) -> float:
        return self.found_s + self.reveal_s


@dataclass(frozen=True)
class CoordinateState:
    phase: str  # "prompt", "countdown" or "reveal"
    timer_remaining_s: float
    sweeps: tuple[tuple[Placement, float], ...]  # the found word, with sweep progress 0..1
    step_progress: float  # 0..1 through the prompt or the reveal. 0 in the countdown
    camera: CameraPose


def plan_coordinate_round(
    grid: Grid, word: str, title: str, subtitle: str, timings: CaseRoundSettings
) -> CoordinateRoundPlan:
    """Raises `PackError` unless `word` is a word that the pack placed in `grid`."""
    target = next((item for item in grid.placements if item.display == word), None)
    if target is None:
        raise PackError("word", f"{word!r} is not a placed word of {grid.grid_id}")
    return CoordinateRoundPlan(
        grid=grid,
        target=target,
        title=title,
        subtitle=subtitle,
        prompt_s=timings.spotlight_prompt_s,
        countdown_s=timings.spotlight_countdown_s,
        reveal_s=timings.spotlight_reveal_s,
        sweep_s=timings.sweep_s,
        low_s=timings.spotlight_tick_s,
    )


def with_reveal(plan: CoordinateRoundPlan, reveal_s: float) -> CoordinateRoundPlan:
    return dataclasses.replace(plan, reveal_s=reveal_s)


def coordinate_state_at(plan: CoordinateRoundPlan, t: float, paper_size: float) -> CoordinateState:
    if t < plan.prompt_s:
        phase, remaining, progress = "prompt", plan.countdown_s, t / plan.prompt_s
    elif t < plan.found_s:
        phase, remaining, progress = "countdown", plan.found_s - t, 0.0
    else:
        phase, remaining = "reveal", 0.0
        progress = min(1.0, (t - plan.found_s) / plan.reveal_s)
    sweeps = ()
    if t >= plan.found_s:
        sweeps = ((plan.target, min(1.0, (t - plan.found_s) / plan.sweep_s)),)
    return CoordinateState(
        phase=phase,
        timer_remaining_s=remaining,
        sweeps=sweeps,
        step_progress=progress,
        # The camera holds the whole board, so the numbers in its margin stay in view.
        camera=CameraPose(paper_size / 2, paper_size / 2, 1.0),
    )
