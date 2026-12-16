"""Speaks a line with its delivery (ADR 0025, amendment 1). It wraps any voice. A line that needs
no change goes to the voice unchanged, so its cached clip is the one it always had. Any other line
is spoken in pieces, and each piece is stretched and made louder before the pieces are joined."""

import hashlib
import json
import subprocess
from pathlib import Path

import numpy as np

from kdp_longform.adapters.ffmpeg_commands import stretch_args
from kdp_longform.application.speech import SpeechClip, SpeechSynth
from kdp_longform.domain.delivery import Piece, delivery_pieces
from kdp_longform.domain.narration import db_to_linear
from kdp_longform.domain.settings import DeliverySettings
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW
from kdp_longform.infrastructure.wav_files import read_wav, wav_seconds, write_wav

STRETCH_TIMEOUT_S = 120
PEAK_LIMIT = 0.98  # emphasis never clips


class DeliveryError(RuntimeError):
    pass


def stretch_wav(source: Path, out: Path, tempo: float, pitch_semitones: float, rate: int) -> None:
    done = subprocess.run(
        stretch_args(source, out, tempo, pitch_semitones, rate),
        capture_output=True,
        stdin=subprocess.DEVNULL,
        timeout=STRETCH_TIMEOUT_S,
        creationflags=NO_WINDOW,
    )
    if done.returncode != 0 or not out.is_file():
        reason = done.stderr.decode("utf-8", "replace").strip()[-200:]
        raise DeliveryError(f"ffmpeg could not change the speed of a clip: {reason}")


def trimmed(
    samples: np.ndarray, settings: DeliverySettings, rate: int, *, start: bool, end: bool
) -> np.ndarray:
    """Cut the silence that the voice puts at the chosen ends, but for a short breath of it."""
    loud = np.flatnonzero(np.abs(samples) > db_to_linear(settings.trim_silence_db))
    if not loud.size:
        return samples
    keep = round(settings.keep_silence_ms / 1000 * rate)
    first = max(0, loud[0] - keep) if start else 0
    last = min(samples.size, loud[-1] + 1 + keep) if end else samples.size
    return samples[first:last]


class DeliverySpeechSynth:
    """One cached WAV per delivered line, beside the voice's own cache."""

    def __init__(
        self,
        inner: SpeechSynth,
        cache: Path,
        settings: DeliverySettings,
        rate: int,
        *,
        native_speed: bool,
    ) -> None:
        self._inner, self._cache, self._settings = inner, cache, settings
        self._rate, self._native_speed = rate, native_speed

    @property
    def new_clips(self) -> int:
        return getattr(self._inner, "new_clips", 0)

    def clip(self, text: str) -> SpeechClip:
        pieces = delivery_pieces(text, self._settings, native_speed=self._native_speed)
        if pieces is None:
            return self._inner.clip(text)
        clips = [self._inner.clip(piece.line) for piece in pieces]
        # A voice names its file after everything that made it, so the names stand for the sound.
        parts = [
            [clip.path.name, piece.tempo, piece.pitch_semitones, piece.gain_db]
            + [piece.pause_before_ms]
            for clip, piece in zip(clips, pieces, strict=True)
        ]
        joins = [self._settings.trim_silence_db, self._settings.keep_silence_ms, self._rate]
        recipe = json.dumps([parts, joins])
        path = self._cache / f"{hashlib.sha256(recipe.encode('utf-8')).hexdigest()}.wav"
        if not path.is_file():
            self._cache.mkdir(parents=True, exist_ok=True)
            write_wav(path, self._joined(clips, pieces, path), self._rate)
        return SpeechClip(path, wav_seconds(path))

    def _joined(self, clips: list[SpeechClip], pieces: tuple[Piece, ...], path: Path) -> np.ndarray:
        parts = []
        for number, (clip, piece) in enumerate(zip(clips, pieces, strict=True)):
            if piece.tempo == 1.0 and piece.pitch_semitones == 0.0:
                samples = read_wav(clip.path, self._rate)
            else:
                temp = path.with_suffix(".stretch.wav")
                try:
                    stretch_wav(clip.path, temp, piece.tempo, piece.pitch_semitones, self._rate)
                    samples = read_wav(temp, self._rate)
                finally:
                    temp.unlink(missing_ok=True)
            # Only the joins are trimmed: the line keeps the voice's own start and end.
            samples = trimmed(
                samples, self._settings, self._rate, start=number > 0, end=number < len(pieces) - 1
            )
            if piece.gain_db:
                peak = float(np.abs(samples).max()) if samples.size else 0.0
                gain = db_to_linear(piece.gain_db)
                samples = samples * (min(gain, PEAK_LIMIT / peak) if peak else gain)
            silence = np.zeros(round(piece.pause_before_ms / 1000 * self._rate), dtype=np.float32)
            parts += [silence, samples]
        return np.concatenate(parts)

    def close(self) -> None:
        getattr(self._inner, "close", lambda: None)()
