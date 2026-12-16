"""Speaks a line with its delivery (ADR 0025, amendments 1 and 2). It wraps any voice. The voice
always speaks the whole line. A marker then lengthens a silence that the voice made, or changes the
speed from such a silence on. Speech is never cut. A line that needs no change keeps its clip."""

import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np

from kdp_longform.adapters.ffmpeg_commands import stretch_args
from kdp_longform.application.speech import SpeechClip, SpeechSynth
from kdp_longform.domain.delivery import Delivery, delivery_of
from kdp_longform.domain.narration import db_to_linear
from kdp_longform.domain.settings import DeliverySettings
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW
from kdp_longform.infrastructure.wav_files import read_wav, wav_seconds, write_wav

STRETCH_TIMEOUT_S = 120
FRAME_S = 0.01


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


def silence_near(
    samples: np.ndarray, position: float, settings: DeliverySettings, rate: int
) -> tuple[int, int] | None:
    """The silence inside the speech that is nearest to `position`, as a share of the speech.
    A short silence inside a word does not count, and nor does one that is far from the mark."""
    frame = round(rate * FRAME_S)
    threshold = db_to_linear(settings.trim_silence_db)
    loud = [
        np.abs(samples[at : at + frame]).max() > threshold for at in range(0, samples.size, frame)
    ]
    if True not in loud:
        return None
    first, last = loud.index(True), len(loud) - 1 - loud[::-1].index(True)
    wanted = first + position * (last - first)
    found, quiet_from = [], None
    for i in range(first, last + 1):
        if not loud[i]:
            quiet_from = i if quiet_from is None else quiet_from
        elif quiet_from is not None:
            if (i - quiet_from) * FRAME_S * 1000 >= settings.min_silence_ms:
                found.append((quiet_from, i))
            quiet_from = None
    distance = {gap: abs((gap[0] + gap[1]) / 2 - wanted) for gap in found}
    near = [gap for gap in found if distance[gap] <= settings.search_share * (last - first)]
    if not near:
        return None
    start, end = min(near, key=distance.__getitem__)
    return start * frame, end * frame


def shaped_parts(
    samples: np.ndarray, delivery: Delivery, settings: DeliverySettings, rate: int
) -> tuple[list[tuple[float, np.ndarray]], int]:
    """The clip as parts of one speed each, with the marked silences lengthened before any
    stretch. Also the number of marks that found no silence."""
    parts: list[tuple[float, list[np.ndarray]]] = [(delivery.tempo, [])]
    taken, missed = 0, 0
    for change in delivery.changes:
        gap = silence_near(samples, change.position, settings, rate)
        middle = None if gap is None else (gap[0] + gap[1]) // 2
        if middle is None or middle <= taken:
            missed += 1
            continue
        # The stretch divides every length by the tempo, so the silence is made that much longer.
        wanted = round(change.pause_ms / 1000 * rate * change.tempo)
        extra = max(0, wanted - (gap[1] - gap[0]))
        parts[-1][1].extend([samples[taken:middle], np.zeros(extra, dtype=np.float32)])
        if change.tempo != parts[-1][0]:
            parts.append((change.tempo, []))
        taken = middle
    parts[-1][1].append(samples[taken:])
    return [(tempo, np.concatenate(pieces)) for tempo, pieces in parts], missed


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
        delivery = delivery_of(text, self._settings, native_speed=self._native_speed)
        if delivery is None:
            return self._inner.clip(text)
        source = self._inner.clip(delivery.line)
        parts, missed = shaped_parts(
            read_wav(source.path, self._rate), delivery, self._settings, self._rate
        )
        if missed:
            print(
                f"warning: delivery: {missed} marker(s) found no silence and are not applied: "
                f"{str(text)!r}",
                file=sys.stderr,
            )
        # A voice names its file after everything that made it, so the name stands for the sound.
        recipe = json.dumps(
            [
                source.path.name,
                delivery.pitch_semitones,
                [[tempo, samples.size] for tempo, samples in parts],
                [self._settings.trim_silence_db, self._settings.min_silence_ms, self._rate],
            ]
        )
        path = self._cache / f"{hashlib.sha256(recipe.encode('utf-8')).hexdigest()}.wav"
        if not path.is_file():
            self._cache.mkdir(parents=True, exist_ok=True)
            joined = [
                self._stretched(samples, tempo, delivery.pitch_semitones, path)
                for tempo, samples in parts
            ]
            write_wav(path, np.concatenate(joined), self._rate)
        return SpeechClip(path, wav_seconds(path))

    def _stretched(self, samples: np.ndarray, tempo: float, pitch: float, path: Path) -> np.ndarray:
        if tempo == 1.0 and pitch == 0.0:
            return samples
        source, out = path.with_suffix(".part.wav"), path.with_suffix(".stretch.wav")
        try:
            write_wav(source, samples, self._rate)
            stretch_wav(source, out, tempo, pitch, self._rate)
            return read_wav(out, self._rate)
        finally:
            source.unlink(missing_ok=True)
            out.unlink(missing_ok=True)

    def close(self) -> None:
        getattr(self._inner, "close", lambda: None)()
