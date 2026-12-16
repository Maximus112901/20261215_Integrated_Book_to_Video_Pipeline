"""One case file puzzle round as a timeline. Pure functions of time.

Establish, solve, word reveal, missing word, hidden clue, case note (docs/plans/case-file-mode.md).
A round with spotlights replaces the free solve by one prompt, countdown and reveal per spotlight
word (docs/plans/spotlight-case-format.md). The sweep then lights only the other words.
"""

import dataclasses
from collections.abc import Sequence
from dataclasses import dataclass

from pack_contract.book import Grid, Placement
from pack_contract.clue import clue_cells, clue_letters
from pack_contract.errors import PackError

from kdp_longform.domain.camera import CameraPose
from kdp_longform.domain.round_plan import round_camera
from kdp_longform.domain.settings import CameraSettings, CaseRoundSettings


def reading_seconds(text: str, words_per_minute: float, minimum_s: float) -> float:
    return max(minimum_s, len(text.split()) * 60 / words_per_minute)


@dataclass(frozen=True)
class Spotlight:
    """One word the viewer hunts alone: a short prompt, a countdown, then the reveal."""

    placement: Placement
    prompt_s: float
    countdown_s: float
    reveal_s: float  # may be longer than the profile's value when the host comment needs it
    low_s: float  # the clock warns in the last part of the countdown

    @property
    def duration_s(self) -> float:
        return self.prompt_s + self.countdown_s + self.reveal_s


@dataclass(frozen=True)
class CaseRoundPlan:
    grid: Grid
    words: tuple[str, ...]  # display forms, in listed order, with the missing word
    targets: tuple[Placement, ...]  # every placed word, in listed order, which is the reveal order
    missing_word: str
    clue: str
    note: str  # the book's story line for this puzzle
    title: str  # header text
    subtitle: str
    establish_s: float
    solve_s: float
    reveal_per_word_s: float
    sweep_s: float
    missing_s: float
    clue_s: float
    clue_build_s: float
    note_s: float
    # With spotlights `solve_s` is their total length and replaces the free solve.
    spotlights: tuple[Spotlight, ...] = ()
    # Above 0: the unused cells light first, the viewer guesses for this long, then the sentence
    # shows. 0 builds the sentence as the cells light up.
    guess_s: float = 0.0
    guess_low_s: float = 0.0  # the clock warns in the last part of the guess window

    @property
    def clue_cells(self) -> tuple[tuple[int, int], ...]:
        return clue_cells(self.grid, self.clue)

    @property
    def reveal_start_s(self) -> float:
        return self.establish_s + self.solve_s

    @property
    def spotlight_starts_s(self) -> tuple[float, ...]:
        starts, at = [], self.establish_s
        for spotlight in self.spotlights:
            starts.append(at)
            at += spotlight.duration_s
        return tuple(starts)

    @property
    def sweep_targets(self) -> tuple[Placement, ...]:
        """The words the sweep lights: every target that no spotlight has shown."""
        shown = {spotlight.placement.display for spotlight in self.spotlights}
        return tuple(target for target in self.targets if target.display not in shown)

    @property
    def found_times_s(self) -> tuple[float, ...]:
        """When each found word starts to light up: one time per target, in time order."""
        step = self.reveal_per_word_s
        times = [
            start + spotlight.prompt_s + spotlight.countdown_s
            for start, spotlight in zip(self.spotlight_starts_s, self.spotlights, strict=True)
        ]
        times += [self.reveal_start_s + i * step for i in range(len(self.sweep_targets))]
        return tuple(times)

    @property
    def missing_start_s(self) -> float:
        return self.reveal_start_s + len(self.sweep_targets) * self.reveal_per_word_s

    @property
    def lit_start_s(self) -> float:
        """When the clue cells start to light up."""
        return self.missing_start_s + self.missing_s

    @property
    def guess_start_s(self) -> float:
        """When the guess window opens. Without a guess it opens and closes at `clue_start_s`."""
        return self.lit_start_s + (self.clue_build_s if self.guess_s else 0.0)

    @property
    def clue_start_s(self) -> float:
        """When the sentence starts to show. With no guess, the cells light as it builds."""
        return self.guess_start_s + self.guess_s

    @property
    def note_start_s(self) -> float:
        return self.clue_start_s + self.clue_s

    @property
    def duration_s(self) -> float:
        return self.note_start_s + self.note_s


def plan_case_timeline(
    grid: Grid,
    words: tuple[str, ...],
    missing_word: str,
    clue: str,
    note: str,
    *,
    title: str,
    subtitle: str,
    timings: CaseRoundSettings,
    solve_s: float,
    spotlight_words: Sequence[str] = (),
    leftover_guess: bool = False,
    countdown_s: float = 0.0,
) -> CaseRoundPlan:
    """`countdown_s` above 0 replaces the profile's countdown of every spotlight.

    Raises `ValueError` for a word with no placement or cells that do not spell the clue, and
    `PackError` for a spotlight word that is not a placed word. A spotlight replaces `solve_s`."""
    by_display = {placement.display: placement for placement in grid.placements}
    targets = []
    for word in words:
        if word == missing_word:
            continue
        if word not in by_display:
            raise ValueError(f"{word} has no placement in grid {grid.grid_id}")
        targets.append(by_display[word])
    clue_cells(grid, clue)
    spotlights = []
    for word in spotlight_words:
        chosen = by_display.get(word)
        if chosen is None or chosen not in targets:
            raise PackError("spotlights", f"{word!r} is not a placed word of grid {grid.grid_id}")
        if any(item.placement == chosen for item in spotlights):
            raise PackError("spotlights", f"{word!r} is listed twice")
        spotlights.append(
            Spotlight(
                chosen,
                timings.spotlight_prompt_s,
                countdown_s or timings.spotlight_countdown_s,
                timings.spotlight_reveal_s,
                timings.spotlight_tick_s,
            )
        )
    if spotlights:
        solve_s = sum(item.duration_s for item in spotlights)
    return CaseRoundPlan(
        grid=grid,
        words=words,
        targets=tuple(targets),
        missing_word=missing_word,
        clue=clue,
        note=note,
        title=title,
        subtitle=subtitle,
        establish_s=timings.establish_s,
        solve_s=solve_s,
        reveal_per_word_s=timings.reveal_per_word_s,
        sweep_s=timings.sweep_s,
        missing_s=timings.missing_s,
        clue_s=timings.clue_s,
        clue_build_s=timings.clue_build_s,
        note_s=reading_seconds(note, timings.reading_wpm, timings.note_min_s)
        + timings.note_extra_s,
        spotlights=tuple(spotlights),
        guess_s=timings.guess_s if leftover_guess else 0.0,
        guess_low_s=timings.spotlight_tick_s,
    )


def with_spotlight_reveals(plan: CaseRoundPlan, reveal_s: Sequence[float]) -> CaseRoundPlan:
    """Give each spotlight its own reveal length. The search window follows their total."""
    spotlights = tuple(
        dataclasses.replace(spotlight, reveal_s=reveal)
        for spotlight, reveal in zip(plan.spotlights, reveal_s, strict=True)
    )
    solve_s = sum(item.duration_s for item in spotlights)
    return dataclasses.replace(plan, spotlights=spotlights, solve_s=solve_s)


@dataclass(frozen=True)
class CaseRoundState:
    # "establish", "solve", "reveal", "missing", "clue" or "note". A round with spotlights has
    # "prompt", "countdown" and "spotlight_reveal" in place of "solve". A round with a leftover
    # guess has "leftover" and "guess" before "clue".
    phase: str
    timer_remaining_s: float
    sweeps: tuple[tuple[Placement, float], ...]  # started reveals with sweep progress 0..1
    clue_lit: int  # how many clue cells, and so clue letters, show
    step_progress: float  # 0..1 through the missing, clue or note step. 0 in other phases
    camera: CameraPose
    spotlight: int = -1  # index of the spotlight in "prompt", "countdown" or "spotlight_reveal"
    countdown_s: float = 0.0  # length of that spotlight's countdown


def case_state_at(
    plan: CaseRoundPlan, t: float, camera: CameraSettings, paper_size: float
) -> CaseRoundState:
    """Everything needed to draw the round at time `t` seconds."""
    step_start, step_s = 0.0, 0.0
    spotlight, remaining, countdown_s = (
        -1,
        max(0.0, plan.solve_s - max(0.0, t - plan.establish_s)),
        0.0,
    )
    if t < plan.establish_s:
        phase = "establish"
    elif t < plan.reveal_start_s:
        phase = "solve"
        if plan.spotlights:
            spotlight, phase, step_start, step_s, remaining = _spotlight_step(plan, t)
            countdown_s = plan.spotlights[spotlight].countdown_s
    elif t < plan.missing_start_s:
        phase = "reveal"
    elif t < plan.lit_start_s:
        phase, step_start, step_s = "missing", plan.missing_start_s, plan.missing_s
    elif t < plan.guess_start_s:
        phase, step_start, step_s = "leftover", plan.lit_start_s, plan.clue_build_s
    elif t < plan.clue_start_s:
        phase = "guess"
        remaining, countdown_s = plan.clue_start_s - t, plan.guess_s
    elif t < plan.note_start_s:
        phase, step_start, step_s = "clue", plan.clue_start_s, plan.clue_s
    else:
        phase, step_start, step_s = "note", plan.note_start_s, plan.note_s
    sweeps = []
    for start, item in zip(plan.spotlight_starts_s, plan.spotlights, strict=True):
        started = start + item.prompt_s + item.countdown_s
        if t >= started:
            sweeps.append((item.placement, min(1.0, (t - started) / plan.sweep_s)))
    for i, placement in enumerate(plan.sweep_targets):
        started = plan.reveal_start_s + i * plan.reveal_per_word_s
        if t >= started:
            sweeps.append((placement, min(1.0, (t - started) / plan.sweep_s)))
    letters = len(clue_letters(plan.clue))
    built = min(1.0, max(0.0, (t - plan.lit_start_s) / plan.clue_build_s))
    return CaseRoundState(
        phase=phase,
        timer_remaining_s=remaining,
        sweeps=tuple(sweeps),
        clue_lit=int(built * letters),
        step_progress=min(1.0, (t - step_start) / step_s) if step_s else 0.0,
        camera=round_camera(t, plan.establish_s, camera, paper_size),
        spotlight=spotlight,
        countdown_s=countdown_s,
    )


def _spotlight_step(plan: CaseRoundPlan, t: float) -> tuple[int, str, float, float, float]:
    """The spotlight at `t`: its index, phase, where the phase starts, its length and the time
    left on its countdown (all of it before the countdown, none after)."""
    for index, (start, item) in enumerate(
        zip(plan.spotlight_starts_s, plan.spotlights, strict=True)
    ):
        countdown_start = start + item.prompt_s
        reveal_start = countdown_start + item.countdown_s
        if t < countdown_start:
            return index, "prompt", start, item.prompt_s, item.countdown_s
        if t < reveal_start:
            return index, "countdown", countdown_start, item.countdown_s, reveal_start - t
        if t < start + item.duration_s or index == len(plan.spotlights) - 1:
            return index, "spotlight_reveal", reveal_start, item.reveal_s, 0.0
    raise AssertionError("a time inside the search window always falls in a spotlight")
