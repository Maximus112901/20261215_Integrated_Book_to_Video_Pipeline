"""Mono 16-bit PCM WAV files, the one format the speech cache, foley, bed and stems use."""

import wave
from pathlib import Path

import numpy as np


class AudioFileError(ValueError):
    pass


def write_wav(path: Path, samples: np.ndarray, sample_rate: int) -> None:
    """Written to a temp name first, so a crash never leaves half a file."""
    pcm = (np.clip(samples, -1.0, 1.0) * 32767).astype("<i2")
    temp = path.with_suffix(".tmp")
    with wave.open(str(temp), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sample_rate)
        handle.writeframes(pcm.tobytes())
    temp.replace(path)


def read_wav(path: Path, sample_rate: int) -> np.ndarray:
    with wave.open(str(path), "rb") as handle:
        if handle.getnchannels() != 1 or handle.getsampwidth() != 2:
            raise AudioFileError(f"{path}: must be mono 16-bit PCM")
        if handle.getframerate() != sample_rate:
            raise AudioFileError(f"{path}: must be {sample_rate} Hz, as [mix] sample_rate says")
        data = handle.readframes(handle.getnframes())
    return np.frombuffer(data, dtype="<i2").astype(np.float32) / 32768.0


def wav_seconds(path: Path) -> float:
    with wave.open(str(path), "rb") as handle:
        return handle.getnframes() / handle.getframerate()
