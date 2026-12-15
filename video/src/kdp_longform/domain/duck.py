"""The bed's gain under speech as piecewise-linear breakpoints. Pure and deterministic."""

from collections.abc import Iterable


def merge_windows(
    windows: Iterable[tuple[float, float]], attack_s: float, release_s: float
) -> list[tuple[float, float]]:
    """Speech windows that overlap once their ramps are added become one window.

    Two cues closer than attack + release would make the bed dip and rise again in a moment.
    """
    merged: list[tuple[float, float]] = []
    for start, end in sorted(windows):
        if end <= start:
            continue
        if merged and start - attack_s <= merged[-1][1] + release_s:
            merged[-1] = (merged[-1][0], max(merged[-1][1], end))
        else:
            merged.append((start, end))
    return merged


def duck_breakpoints(
    windows: Iterable[tuple[float, float]],
    duration_s: float,
    duck_db: float,
    attack_s: float,
    release_s: float,
) -> list[tuple[float, float]]:
    """(time, gain dB) points. The bed is at 0 dB, falls to `duck_db` by the time speech starts,
    and rises back to 0 dB over `release_s` after it ends. Ramps are cut at the episode's edges."""
    points: list[tuple[float, float]] = [(0.0, 0.0)]
    for start, end in merge_windows(windows, attack_s, release_s):
        start, end = max(0.0, start), min(duration_s, end)
        if end <= start:
            continue
        ramp_start = max(0.0, start - attack_s)
        if ramp_start == 0.0:
            # Speech at the very start: the bed starts ducked, at the depth the ramp would reach.
            reached = duck_db if attack_s == 0 else duck_db * (1 - (start - 0.0) / attack_s)
            points = [(0.0, min(0.0, reached))]
        else:
            points.append((ramp_start, 0.0))
        points.append((start, duck_db))
        points.append((end, duck_db))
        if end < duration_s:
            release_end = min(duration_s, end + release_s)
            # A release cut at the end of the episode stops part of the way up.
            full = release_end == end + release_s
            gain = 0.0 if full else duck_db * (1 - (release_end - end) / release_s)
            points.append((release_end, gain))
    if points[-1][0] < duration_s:
        points.append((duration_s, points[-1][1]))
    return points
