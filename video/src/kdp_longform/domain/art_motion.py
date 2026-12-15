"""Motion of book art as pure functions of time (ADR 0010). Nothing here draws."""

import math
from dataclasses import dataclass

from kdp_longform.domain.camera import ease_in_out_cubic
from kdp_longform.domain.settings import Rect


@dataclass(frozen=True)
class Keyframe:
    at_s: float
    value: float


@dataclass(frozen=True)
class Track:
    """A value that eases from one keyframe to the next. Before the first and after the last
    keyframe it holds. The value depends only on the time, so two renders match."""

    keyframes: tuple[Keyframe, ...]

    def __post_init__(self) -> None:
        if not self.keyframes:
            raise ValueError("a track needs at least one keyframe")
        times = [key.at_s for key in self.keyframes]
        if any(later <= earlier for earlier, later in zip(times, times[1:], strict=False)):
            raise ValueError("keyframe times must rise")

    def value_at(self, t: float) -> float:
        keys = self.keyframes
        if t <= keys[0].at_s:
            return keys[0].value
        for before, after in zip(keys, keys[1:], strict=False):
            if t < after.at_s:
                progress = (t - before.at_s) / (after.at_s - before.at_s)
                return before.value + (after.value - before.value) * ease_in_out_cubic(progress)
        return keys[-1].value


def ramp(start: float, end: float, duration_s: float) -> Track:
    """An eased move from `start` at 0 s to `end` at `duration_s`."""
    return Track((Keyframe(0.0, start), Keyframe(max(duration_s, 1e-9), end)))


def wave(t: float, amplitude: float, period_s: float, phase: float = 0.0) -> float:
    """A sine between -amplitude and +amplitude."""
    return amplitude * math.sin(2 * math.pi * t / period_s + phase)


def fade_window(t: float, fade_in_s: float, fade_out_start_s: float | None, fade_s: float) -> float:
    """Opacity 0..1: rises over `fade_in_s` from 0 s, falls over `fade_s` ending at the start."""
    rise = 1.0 if fade_in_s <= 0 else min(1.0, max(0.0, t / fade_in_s))
    if fade_out_start_s is None:
        return rise
    fall = min(1.0, max(0.0, (fade_out_start_s - t) / fade_s))
    return min(rise, fall)


def pulse_amount(t: float, starts: tuple[float, ...], duration_s: float) -> float:
    """0..1: each start raises a smooth bump that lasts `duration_s`. Bumps do not add up."""
    best = 0.0
    for start in starts:
        age = t - start
        if 0 <= age < duration_s:
            best = max(best, math.sin(math.pi * age / duration_s))
    return best


def mix_color(
    first: tuple[int, int, int], second: tuple[int, int, int], share: float
) -> tuple[int, int, int]:
    """`first` at share 0, `second` at share 1, a straight blend between."""
    return tuple(round(a + (b - a) * share) for a, b in zip(first, second, strict=True))


def tilted_bounds(width: float, height: float, max_degrees: float) -> tuple[float, float]:
    """The size of the box that holds a `width` x `height` picture turned by up to
    `max_degrees` either way. Layouts reserve this box, so a tilt never leaves its place."""
    angle = math.radians(abs(max_degrees))
    cos, sin = math.cos(angle), math.sin(angle)
    return width * cos + height * sin, width * sin + height * cos


def centered(box: Rect, width: float, height: float) -> Rect:
    return Rect(box.x + (box.w - width) / 2, box.y + (box.h - height) / 2, width, height)
