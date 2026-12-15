"""`voice-audition`: the same lines in every candidate voice, for the owner's ear (owner stop B).

Each voice gets one WAV per line and one joined WAV with a gap between the lines, so the owner
can listen to a voice in one go. Files go to work/, because an audition is not an episode."""

from collections.abc import Mapping
from pathlib import Path

import numpy as np

from kdp_longform.application.speech import SpeechSynth
from kdp_longform.domain.narration import db_to_linear, gap_factor, punctuation_pause_s
from kdp_longform.domain.settings import MixSettings, NarrationSettings
from kdp_longform.infrastructure.wav_files import read_wav, write_wav

GAP_S = 0.8


def read_lines(text: str) -> list[str]:
    return [
        line.strip()
        for line in text.splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]


def audition(
    voices: Mapping[str, SpeechSynth], lines: list[str], out: Path, rate: int
) -> list[Path]:
    """Render every line in every voice. Returns the joined file of each voice."""
    joined_files = []
    for name, synth in voices.items():
        folder = out / name
        folder.mkdir(parents=True, exist_ok=True)
        pieces: list[np.ndarray] = []
        for number, line in enumerate(lines, start=1):
            clip = synth.clip(line)
            samples = read_wav(clip.path, rate)
            write_wav(folder / f"{number:02d}.wav", samples, rate)
            pieces += [samples, np.zeros(round(GAP_S * rate), dtype=np.float32)]
            print(f"{name} line {number}: {clip.duration_s:.1f} s", flush=True)
        joined = out / f"{name}.wav"
        write_wav(joined, np.concatenate(pieces), rate)
        joined_files.append(joined)
    return joined_files


def humanized(
    lines: list[tuple[str, np.ndarray]],
    breaths: list[np.ndarray],
    room: np.ndarray | None,
    mix: MixSettings,
    narration: NarrationSettings,
) -> np.ndarray:
    """The lines as the video plays them: a breath before a long line, a gap that varies per
    line, and room tone under everything. Same settings as the video, so the owner hears the
    real result. A gap grows when it is too short to hold the breath."""
    rate = mix.sample_rate
    pieces: list[tuple[int, np.ndarray, float]] = []  # (start sample, clip, gain)
    at = round(narration.lead_s * rate)
    breath_count = 0
    for text, samples in lines:
        if samples.size / rate >= mix.breath_min_line_s and breaths:
            breath = breaths[breath_count % len(breaths)]
            breath_count += 1
            room_needed = breath.size + round(mix.breath_gap_s * rate)
            pieces.append((at, breath, db_to_linear(mix.breath_level_db)))
            at += room_needed
        pieces.append((at, samples, db_to_linear(mix.voice_db)))
        gap_s = narration.gap_s * (1 + narration.gap_jitter * gap_factor(text))
        gap_s += punctuation_pause_s(text, narration.punctuation_pauses)
        at += samples.size + round(gap_s * rate)
    total = at - round(narration.gap_s * rate) + round(narration.tail_s * rate)
    track = np.zeros(max(total, 1), dtype=np.float32)
    if room is not None and room.size:
        count = track.size
        floor = np.tile(room, count // room.size + 1)[:count]
        track += floor * db_to_linear(mix.room_db)
    for start, clip, gain in pieces:
        track[start : start + clip.size] += clip[: track.size - start] * gain
    return track
