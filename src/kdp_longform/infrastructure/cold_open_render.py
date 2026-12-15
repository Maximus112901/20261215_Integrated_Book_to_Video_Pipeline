"""Sound, muxing, frame hashes and the contact sheet of the standalone cold open (ADR 0023)."""

import subprocess
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

from kdp_longform.domain.cold_open_timeline import SoundCue
from kdp_longform.domain.settings import ColdOpenMixSettings
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.licensed_files import LicensedFolder
from kdp_longform.infrastructure.wav_files import read_wav, write_wav

NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
SHEET_CELL = (480, 270)
SHEET_LABEL_PX = 34


def mix_cold_open(
    cues: tuple[SoundCue, ...],
    sounds: LicensedFolder,
    mix: ColdOpenMixSettings,
    length_s: float,
    drone_gap: tuple[float, float],
    cut_s: float,
    rate: int,
    out: Path,
) -> None:
    """Place every cue at its time and level. The drone fades out for beat 6 and stops dead at
    the hard cut to black, like the picture. Every file passes the licence gate."""
    total = np.zeros(int(length_s * rate) + 1)
    for cue in cues:
        samples = read_wav(sounds.path(f"{cue.sound}.wav"), rate)
        if cue.sound == "drone":
            samples = samples * _drone_envelope(samples.size, drone_gap, cut_s, mix, rate)
        start = int(round(cue.start_s * rate))
        end = min(total.size, start + samples.size)
        if start < total.size:
            total[start:end] += samples[: end - start] * 10 ** (mix.gains_db[cue.sound] / 20)
    peak = float(np.max(np.abs(total)))
    if peak > 0:
        total *= mix.peak / peak
    write_wav(out, total, rate)


def _drone_envelope(
    count: int, gap: tuple[float, float], cut_s: float, mix: ColdOpenMixSettings, rate: int
) -> np.ndarray:
    seconds = np.arange(count) / rate
    fade = mix.drone_fade_s
    down = np.clip((gap[0] - seconds) / fade, 0, 1)
    up = np.clip((seconds - gap[1]) / fade, 0, 1)
    envelope = np.maximum(down, up)
    envelope[seconds >= cut_s] = 0.0
    return envelope


def mux_args(video: Path, audio: Path, out: Path, ffmpeg: str = "ffmpeg") -> list[str]:
    return [
        ffmpeg,
        "-y",
        "-v",
        "error",
        "-i",
        str(video),
        "-i",
        str(audio),
        "-map",
        "0:v:0",
        "-map",
        "1:a:0",
        "-c:v",
        "copy",
        "-c:a",
        "aac",
        "-b:a",
        "192k",
        "-shortest",
        str(out),
    ]


def run(args: list[str]) -> str:
    done = subprocess.run(
        args, capture_output=True, text=True, creationflags=NO_WINDOW, check=False
    )
    if done.returncode != 0:
        raise RuntimeError(f"{Path(args[0]).name} failed: {done.stderr.strip()[-400:]}")
    return done.stdout


def frame_hashes(video: Path, ffmpeg: str = "ffmpeg") -> list[str]:
    """One MD5 per decoded frame, so two renders can be compared frame by frame."""
    text = run([ffmpeg, "-v", "error", "-i", str(video), "-map", "0:v", "-f", "framemd5", "-"])
    return [line.rsplit(",", 1)[-1].strip() for line in text.splitlines() if line[:1].isdigit()]


def grab_frame(video: Path, at_s: float, out: Path, ffmpeg: str = "ffmpeg") -> None:
    run(
        [
            ffmpeg,
            "-y",
            "-v",
            "error",
            "-ss",
            f"{at_s:.3f}",
            "-i",
            str(video),
            "-frames:v",
            "1",
            str(out),
        ]
    )


def contact_sheet(
    rows: list[tuple[str, list[Path]]],
    labels: list[str],
    fonts: FontRegistry,
    font_id: str,
    out: Path,
) -> None:
    """One row per look (masked, unmasked), one column per beat, each frame labelled."""
    width, height = SHEET_CELL
    margin = 12
    head = SHEET_LABEL_PX + 16
    columns = len(labels)
    sheet = Image.new(
        "RGB",
        (240 + columns * (width + margin) + margin, head + len(rows) * (height + margin) + margin),
        "#15161a",
    )
    draw = ImageDraw.Draw(sheet)
    font = fonts.load(font_id, SHEET_LABEL_PX)
    for column, label in enumerate(labels):
        draw.text((240 + margin + column * (width + margin), 8), label, fill="#e8e4da", font=font)
    for row, (name, frames) in enumerate(rows):
        top = head + row * (height + margin)
        draw.text((margin, top + height // 2 - 20), name, fill="#e8e4da", font=font)
        for column, path in enumerate(frames):
            with Image.open(path) as frame:
                cell = frame.convert("RGB").resize(SHEET_CELL, Image.Resampling.LANCZOS)
            sheet.paste(cell, (240 + margin + column * (width + margin), top))
    sheet.save(out)
