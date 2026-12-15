"""Local speech with Kokoro-82M through kokoro-onnx (ADR 0003). Loads files from disk only."""

import hashlib
import importlib.metadata
from pathlib import Path

from kdp_longform.application.speech import SpeechClip, speech_cache_key
from kdp_longform.domain.narration import speed_of
from kdp_longform.domain.settings import VoiceSettings
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.wav_files import wav_seconds, write_wav

ENGINE = "kokoro-onnx"


def file_sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for block in iter(lambda: handle.read(1 << 20), b""):
            digest.update(block)
    return digest.hexdigest()


def checked_model_files(folder: Path, voice: VoiceSettings) -> tuple[Path, Path]:
    """The model and voice files, if listed in LICENCES.toml and equal to the pinned hashes."""
    licensed = LicensedFolder(folder)
    files = []
    for name, expected in (
        (voice.model_file, voice.model_sha256),
        (voice.voices_file, voice.voices_sha256),
    ):
        path = licensed.path(name)
        if file_sha256(path) != expected:
            raise AssetLicenceError(f"{path} does not match the SHA-256 in config/audio.toml")
        files.append(path)
    return files[0], files[1]


class KokoroSpeechSynth:
    """One cached WAV per line. The model loads only when a line is not cached yet."""

    def __init__(self, model_folder: Path, cache: Path, voice: VoiceSettings) -> None:
        self._cache = cache
        self._voice = voice
        self._version = f"{ENGINE} {importlib.metadata.version(ENGINE)}"
        self._engine = None
        self.new_clips = 0
        # Checked even when every line is cached, so a missing or changed model always fails.
        self._files = checked_model_files(model_folder, voice)

    def clip(self, text: str) -> SpeechClip:
        path = self._cache / f"{speech_cache_key(text, self._voice, self._version)}.wav"
        if not path.is_file():
            samples, sample_rate = self._load().create(
                str(text),
                voice=self._voice.voice,
                speed=speed_of(text) or self._voice.speed,
                lang=self._voice.lang,
            )
            self._cache.mkdir(parents=True, exist_ok=True)
            write_wav(path, samples, sample_rate)
            self.new_clips += 1
        return SpeechClip(path, wav_seconds(path))

    def _load(self):
        if self._engine is None:
            from kokoro_onnx import Kokoro  # slow import, needed only on a cache miss

            model, voices = self._files
            self._engine = Kokoro(str(model), str(voices))
            if self._voice.voice not in self._engine.get_voices():
                raise AssetLicenceError(f"voice {self._voice.voice!r} is not in {voices.name}")
        return self._engine
