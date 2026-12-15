"""One word-search round as a timeline: establish, solve, reveal, recap. Pure functions of time."""

from dataclasses import dataclass

from kdp_longform.domain.book import Grid, Placement
from kdp_longform.domain.camera import CameraPose, blend, clamp_box, drift_offset
from kdp_longform.domain.geometry import GridGeometry
from kdp_longform.domain.settings import CameraSettings, PacingSettings, Rect, TimerSettings

LEVELS = ("normal", "a_bit_tricky", "hard", "bonus_boss")


def solve_seconds(level: str, targets: int, grid_size: int, timer: TimerSettings) -> float:
    """ADR 0005: clamp(base + targets * per_target[level] * cells / 169, min, max)."""
    raw = timer.base_s + targets * timer.per_target_s[level] * (grid_size**2) / 169
    return min(timer.max_s, max(timer.min_s, raw))


@dataclass(frozen=True)
class RoundPlan:
    grid: Grid
    targets: tuple[Placement, ...]  # in reveal order
    level: str
    title: str  # header text
    subtitle: str
    establish_s: float
    solve_s: float
    reveal_per_word_s: float
    recap_s: float
    points_offered_before: int
    points_total: int

    @property
    def reveal_start_s(self) -> float:
        return self.establish_s + self.solve_s

    @property
    def duration_s(self) -> float:
        return self.reveal_start_s + len(self.targets) * self.reveal_per_word_s + self.recap_s


@dataclass(frozen=True)
class RoundState:
    phase: str  # "establish", "solve", "reveal" or "recap"
    timer_remaining_s: float
    solve_s: float
    sweeps: tuple[tuple[Placement, float], ...]  # started reveals with sweep progress 0..1
    camera: CameraPose
    points_shown: int


def plan_round(
    grid: Grid,
    target_words: list[str],
    level: str,
    *,
    title: str,
    subtitle: str,
    pacing: PacingSettings,
    timer: TimerSettings,
    points_offered_before: int = 0,
    points_total: int | None = None,
) -> RoundPlan:
    by_word = {placement.word: placement for placement in grid.placements}
    targets = []
    for word in target_words:
        if word not in by_word:
            raise ValueError(f"{word} has no placement in grid {grid.grid_id}")
        targets.append(by_word[word])
    return RoundPlan(
        grid=grid,
        targets=tuple(targets),
        level=level,
        title=title,
        subtitle=subtitle,
        establish_s=pacing.establish_s,
        solve_s=solve_seconds(level, len(targets), grid.size, timer),
        reveal_per_word_s=pacing.reveal_per_word_s,
        recap_s=pacing.recap_s,
        points_offered_before=points_offered_before,
        points_total=points_total if points_total is not None else len(targets),
    )


def _overview(paper_size: float, zoom: float) -> CameraPose:
    return CameraPose(paper_size / 2, paper_size / 2, zoom)


def round_camera(
    t: float, establish_s: float, camera: CameraSettings, paper_size: float
) -> CameraPose:
    """The camera of every round: a push-in while the grid appears, then it holds."""
    settled = _overview(paper_size, camera.establish_zoom_end)
    pose = settled
    if t < establish_s:
        pose = blend(_overview(paper_size, 1.0), settled, t / establish_s)
    drift_x, drift_y = drift_offset(t, camera)
    return CameraPose(pose.cx + drift_x, pose.cy + drift_y, pose.zoom)


def state_at(
    plan: RoundPlan,
    t: float,
    geometry: GridGeometry,
    camera: CameraSettings,
    pacing: PacingSettings,
    paper_size: float,
) -> RoundState:
    """Everything needed to draw the board at time `t` seconds into the round.

    `geometry` and the camera use board-local pixels. `paper_size` is the side of the whole board
    paper, which is larger than the grid so the camera can push in without cutting letters.
    """
    reveal_start = plan.reveal_start_s
    sweeps: list[tuple[Placement, float]] = []
    if t < plan.establish_s:
        phase = "establish"
    elif t < reveal_start:
        phase = "solve"
    else:
        since = t - reveal_start
        index = int(since // plan.reveal_per_word_s)
        phase = "recap" if index >= len(plan.targets) else "reveal"
        for i, placement in enumerate(plan.targets):
            started = reveal_start + i * plan.reveal_per_word_s
            if t >= started:
                sweeps.append((placement, min(1.0, (t - started) / pacing.sweep_s)))
    # The owner found the per-word pan and zoom distracting, so no phase moves to a word.
    # Any slow drift comes from the config (ADR 0008).
    pose = round_camera(t, plan.establish_s, camera, paper_size)
    remaining = max(0.0, plan.solve_s - max(0.0, t - plan.establish_s))
    return RoundState(
        phase=phase,
        timer_remaining_s=remaining,
        solve_s=plan.solve_s,
        sweeps=tuple(sweeps),
        camera=pose,
        points_shown=plan.points_offered_before + len(plan.targets),
    )


def camera_box(pose: CameraPose, board_size: float, camera: CameraSettings) -> Rect:
    return clamp_box(pose.cx, pose.cy, pose.zoom, board_size, camera.max_zoom)
