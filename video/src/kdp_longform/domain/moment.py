"""A moment: one story beat shown as one to four camera shots of a plate (ADR 0011).

Pure data and pure functions of time. Nothing here reads a file.
"""

import math
from dataclasses import dataclass

ANGLES = ("wide", "medium", "close", "over_shoulder", "top")
CAMERA_PATHS = ("push", "pull", "pan_left", "pan_right", "tilt_up", "tilt_down", "drift", "hold")
TRANSITIONS = ("cut", "match_cut", "dissolve", "flash")
EFFECTS = (
    "dust",
    "light_pool",
    "flicker",
    "rain",
    "smoke",
    "lamp_swing",
    "shadow_cross",
    "vignette",
    "snow",
)
# The planner's story beats a moment may fill.
BEATS = ("opening", "discovery", "clue", "lineup", "reveal", "solution")
ACTOR_KINDS = ("detective", "silhouette")
FACINGS = ("left", "right")


@dataclass(frozen=True)
class Shot:
    plate: str  # "<room>-<angle>"
    camera: str
    seconds: float
    transition: str  # into the next shot. The last shot's transition is "cut".


@dataclass(frozen=True)
class Keyframe:
    at: float  # seconds from the start of the moment
    x: float  # centre of the feet on the plate, 0 to 1
    y: float  # feet line, 0 to 1
    pose: str
    expression: str


@dataclass(frozen=True)
class Actor:
    kind: str
    facing: str
    scale: float
    keyframes: tuple[Keyframe, ...]


@dataclass(frozen=True)
class EffectUse:
    name: str
    intensity: float


@dataclass(frozen=True)
class Moment:
    moment_id: str
    beat: str
    shots: tuple[Shot, ...]
    actors: tuple[Actor, ...]
    props: tuple[str, ...]  # item names of the pack
    effects: tuple[EffectUse, ...]
    loop: bool
    lines: tuple[str, ...]  # narration line keys

    @property
    def seconds(self) -> float:
        return sum(shot.seconds for shot in self.shots)

    def pattern(self) -> tuple[str, ...]:
        """What the repetition guard compares: each shot's angle and camera path."""
        return tuple(f"{shot.plate.rsplit('-', 1)[-1]}:{shot.camera}" for shot in self.shots)


def plate_angle(plate: str) -> str:
    return plate.rsplit("-", 1)[-1]


def shot_at(moment: Moment, t: float) -> tuple[int, float]:
    """The index of the shot at time `t` and the progress through it, 0 to 1."""
    start = 0.0
    for index, shot in enumerate(moment.shots):
        if t < start + shot.seconds or index == len(moment.shots) - 1:
            progress = (t - start) / shot.seconds
            return index, min(1.0, max(0.0, progress))
        start += shot.seconds
    raise ValueError("a moment has at least one shot")


def camera_view(
    camera: str,
    progress: float,
    t: float,
    *,
    max_zoom: float,
    zoom_travel: float,
    pan_travel: float,
    drift_amplitude: float,
    shake_amplitude: float,
    shake_hz: float,
    loop_s: float | None = None,
) -> tuple[float, float, float]:
    """Zoom and the centre of the view as shares of the plate: (zoom, cx, cy).

    With `loop_s` the moves are sines of that period, so the last frame is the first one.
    """
    ease = progress * progress * (3 - 2 * progress)
    if loop_s is not None:
        ease = 0.5 - 0.5 * math.cos(2 * math.pi * t / loop_s)
    zoom, cx, cy = 1.0, 0.5, 0.5
    if camera == "push":
        zoom = 1.0 + zoom_travel * ease
    elif camera == "pull":
        zoom = 1.0 + zoom_travel * (1 - ease)
    elif camera in ("pan_left", "pan_right"):
        zoom = 1.0 + zoom_travel
        sign = -1 if camera == "pan_left" else 1
        cx = 0.5 - sign * pan_travel / 2 + sign * pan_travel * ease
    elif camera in ("tilt_up", "tilt_down"):
        zoom = 1.0 + zoom_travel
        sign = -1 if camera == "tilt_up" else 1
        cy = 0.5 - sign * pan_travel / 2 + sign * pan_travel * ease
    elif camera == "drift":
        zoom = 1.0 + drift_amplitude * 4
        cx += drift_amplitude * math.sin(t * 0.9)
        cy += drift_amplitude * 0.6 * math.sin(t * 0.63 + 1.3)
    if camera == "hold":
        zoom = 1.0 + shake_amplitude * 6
        cx += shake_amplitude * math.sin(2 * math.pi * shake_hz * t)
        cy += shake_amplitude * math.sin(2 * math.pi * shake_hz * t * 1.37 + 0.8)
    zoom = min(max_zoom, max(1.0, zoom))
    half = 0.5 / zoom
    return zoom, min(1 - half, max(half, cx)), min(1 - half, max(half, cy))


def actor_state(actor: Actor, t: float) -> tuple[float, float, str, str] | None:
    """Where the actor is at `t`, as (x, y, pose, expression). None before the first
    keyframe and after the last one: the figure enters and leaves."""
    frames = actor.keyframes
    if t < frames[0].at or t > frames[-1].at:
        return None
    for before, after in zip(frames, frames[1:], strict=False):
        if before.at <= t <= after.at:
            span = after.at - before.at
            share = 0.0 if span == 0 else (t - before.at) / span
            x = before.x + (after.x - before.x) * share
            y = before.y + (after.y - before.y) * share
            # A pose holds until the next keyframe: it is a swap, not a blend.
            return (
                (x, y, before.pose, before.expression)
                if t < after.at
                else (
                    x,
                    y,
                    after.pose,
                    after.expression,
                )
            )
    last = frames[-1]
    return last.x, last.y, last.pose, last.expression


@dataclass(frozen=True)
class MomentRules:
    """The tunable values of `config/moments.toml`."""

    min_moment_s: float
    max_moment_s: float
    max_shots: int
    min_shot_s: float
    max_zoom: float
    zoom_travel: float
    pan_travel: float
    drift_amplitude: float
    shake_amplitude: float
    shake_hz: float
    dissolve_s: float
    flash_s: float
    min_intensity: float
    max_intensity: float
    loop_limit: float
    actor_height: float
