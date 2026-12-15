"""`voice-narrate` (ADR 0025): the lines of a text file in the designed voice. Writes numbered
WAVs, one merged track and `timestamps.json` to `work/voice_narrate/<profile>/`. The times come
from the measured clip lengths."""

import json
from pathlib import Path

import numpy as np

from kdp_longform.application.narration_track import line_times, timestamps_json
from kdp_longform.application.speech import SpeechSynth
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.wav_files import read_wav, write_wav


def narrate(
    synth: SpeechSynth, lines: list[str], out: Path, rate: int, narration: NarrationSettings
) -> list[Path]:
    out.mkdir(parents=True, exist_ok=True)
    clips = [read_wav(synth.clip(line).path, rate) for line in lines]
    files = []
    for number, samples in enumerate(clips, start=1):
        path = out / f"{number:02d}.wav"
        write_wav(path, samples, rate)
        files.append(path)
    durations = [samples.size / rate for samples in clips]
    times = line_times(lines, durations, narration.gap_s, narration.lead_s)
    gap = np.zeros(round(narration.gap_s * rate), dtype=np.float32)
    pieces = [np.zeros(round(narration.lead_s * rate), dtype=np.float32)]
    for index, samples in enumerate(clips):
        pieces += [samples] if index == len(clips) - 1 else [samples, gap]
    merged = np.concatenate(pieces)
    merged_path = out / "merged.wav"
    write_wav(merged_path, merged, rate)
    stamps = out / "timestamps.json"
    stamps.write_text(
        json.dumps(timestamps_json(times, merged.size / rate), indent=2, ensure_ascii=False),
        encoding="utf-8",
    )
    return [*files, merged_path, stamps]
