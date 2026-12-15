"""The cold open's motion check (ADR 0023, criterion 7): sample a frame every 0.5 s and measure
how much changed between neighbours.

It runs on the `qa` render, which has no camera move and no grain, so any change it finds is the
figure, a prop, a particle or the light. The maths is pure numpy; ffmpeg only decodes.
"""

import subprocess
from dataclasses import dataclass
from pathlib import Path

import numpy as np

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SAMPLE_SIZE = (480, 270)  # small enough to be fast, large enough for a typed letter


@dataclass(frozen=True)
class MotionPair:
    start_s: float  # the earlier sample
    changed_share: float  # share of pixels that changed by more than the level
    exempt: bool  # inside a planned stillness


def sample_args(video: Path, step_s: float, ffmpeg: str = "ffmpeg") -> list[str]:
    width, height = SAMPLE_SIZE
    return [
        ffmpeg,
        "-v",
        "error",
        "-i",
        str(video),
        "-vf",
        f"fps=1/{step_s:g}:round=down,scale={width}:{height},format=gray",
        "-f",
        "rawvideo",
        "-",
    ]


def sample_frames(video: Path, step_s: float, ffmpeg: str = "ffmpeg") -> np.ndarray:
    done = subprocess.run(
        sample_args(video, step_s, ffmpeg),
        capture_output=True,
        creationflags=NO_WINDOW,
        check=False,
    )
    if done.returncode != 0:
        raise RuntimeError(f"ffmpeg could not sample {video}: {done.stderr.decode()[-300:]}")
    width, height = SAMPLE_SIZE
    return np.frombuffer(done.stdout, dtype=np.uint8).reshape(-1, height, width)


def changed_shares(frames: np.ndarray, level: int) -> list[float]:
    """For each neighbouring pair, the share of pixels that moved by more than `level`."""
    moved = np.abs(np.diff(frames.astype(np.int16), axis=0)) > level
    return [float(share) for share in moved.mean(axis=(1, 2))]


def motion_pairs(
    shares: list[float], step_s: float, stillness: tuple[float, float]
) -> tuple[MotionPair, ...]:
    """Name each pair by its first sample's time. A pair with both samples inside the planned
    stillness is exempt (the brief allows beat 7's 0.5 s of stillness)."""
    start, end = stillness
    return tuple(
        MotionPair(i * step_s, share, start - 1e-9 <= i * step_s and (i + 1) * step_s <= end + 1e-9)
        for i, share in enumerate(shares)
    )


def still_pairs(pairs: tuple[MotionPair, ...], min_share: float) -> tuple[MotionPair, ...]:
    """The pairs that fail: too little change, and not exempt."""
    return tuple(pair for pair in pairs if pair.changed_share < min_share and not pair.exempt)
