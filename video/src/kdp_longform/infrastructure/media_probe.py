"""Measures a finished MP4 with ffmpeg and ffprobe, and cuts review frames out of it."""

import re
import subprocess
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import ebur128_args, parse_ebur128
from kdp_longform.application.release_qa import Measured, Silence
from kdp_longform.application.release_settings import QaSettings, ReviewSettings
from kdp_longform.application.render_scheduler import RenderError

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)


def _run(args: list[str]) -> subprocess.CompletedProcess[str]:
    # stdin is closed: ffmpeg otherwise reads keys from it and can wait forever.
    try:
        return subprocess.run(
            args,
            check=True,
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
    except (OSError, subprocess.CalledProcessError) as error:
        raise RenderError(f"{args[0]} failed: {getattr(error, 'stderr', error)}") from error


def duration_args(video: Path) -> list[str]:
    return [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", str(video),
    ]  # fmt: skip


def silence_args(video: Path, floor_db: float, minimum_s: float) -> list[str]:
    return [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(video), "-map", "0:a:0",
        "-af", f"silencedetect=noise={floor_db:g}dB:d={minimum_s:g}", "-f", "null", "-",
    ]  # fmt: skip


def parse_silences(stderr: str) -> tuple[Silence, ...]:
    """Each `silence_end` line says when the quiet stretch ended and how long it lasted."""
    found = []
    for end, length in re.findall(
        r"silence_end: (-?\d+(?:\.\d+)?) \| silence_duration: (\d+(?:\.\d+)?)", stderr
    ):
        found.append(Silence(float(end) - float(length), float(length)))
    # A silence that runs to the end of the file has a start line and no end line.
    last_start = re.findall(r"silence_start: (-?\d+(?:\.\d+)?)", stderr)
    if len(last_start) > len(found):
        start = float(last_start[-1])
        found.append(Silence(start, float("inf")))
    return tuple(found)


def keyframe_args(video: Path, at_s: float, out: Path, review: ReviewSettings) -> list[str]:
    return [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-ss", f"{at_s:.3f}",
        "-i", str(video), "-frames:v", "1", "-vf", f"scale={review.keyframe_width_px}:-2",
        "-q:v", str(review.keyframe_quality), str(out),
    ]  # fmt: skip


def measure_duration(video: Path) -> float:
    return float(_run(duration_args(video)).stdout.strip())


def measure(video: Path, rules: QaSettings) -> Measured:
    duration = measure_duration(video)
    _, integrated, peak = parse_ebur128(_run(ebur128_args(video)).stderr)
    quiet = _run(silence_args(video, rules.silence_floor_db, rules.max_silence_s)).stderr
    return Measured(duration, integrated, peak, parse_silences(quiet))


def export_keyframe(video: Path, at_s: float, out: Path, review: ReviewSettings) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    _run(keyframe_args(video, at_s, out, review))
    if not out.is_file():
        raise RenderError(f"no frame was written at {at_s:.1f} s")
