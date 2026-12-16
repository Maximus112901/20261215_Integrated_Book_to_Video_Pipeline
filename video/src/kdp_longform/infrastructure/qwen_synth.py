"""The designed narrator voice (ADR 0025): `Qwen3-TTS-12Hz-0.6B-Base` speaks each line with the
profile's reference WAV and transcript. The model is a clone of the designed sample, never of a
person. The child process starts only when a line is not cached."""

from pathlib import Path

from kdp_longform.application.speech import SpeechClip, qwen_cache_key
from kdp_longform.domain.settings import QWEN_SAMPLING_NAMES, QwenVoiceSettings
from kdp_longform.infrastructure.kokoro_synth import file_sha256
from kdp_longform.infrastructure.profile_files import (
    REFERENCE,
    TRANSCRIPT,
    load_profile,
    profile_folder,
)
from kdp_longform.infrastructure.qwen_child import (
    QwenChild,
    checked_qwen_folder,
    package_version,
)
from kdp_longform.infrastructure.wav_files import wav_seconds


class QwenSpeechSynth:
    """One cached WAV per line."""

    def __init__(self, root: Path, cache: Path, voice: QwenVoiceSettings, work: Path) -> None:
        self._root, self._cache, self._voice, self._work = root, cache, voice, work
        if not voice.profile:
            raise ValueError(
                "config/voice_qwen.toml [voice] profile is empty: design a voice first"
            )
        # Checked even when every line is cached, so a missing profile or model always fails.
        folder = profile_folder(root, voice.profile)
        load_profile(folder)  # refuses a changed WAV or transcript
        self._folder = folder
        self._model = checked_qwen_folder(
            root / "input" / "models", voice.narrate_model_folder, voice.narrate_model_sha256
        )
        self._reference_sha256 = file_sha256(folder / REFERENCE)
        self._version = package_version(root, voice)
        self._child: QwenChild | None = None
        self.new_clips = 0
        self.peak_vram_mb = 0  # the highest the worker reported in this run

    def clip(self, text: str) -> SpeechClip:
        key = qwen_cache_key(text, self._voice, self._reference_sha256, self._version)
        path = self._cache / f"{key}.wav"
        if not path.is_file():
            self._cache.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp.wav")
            try:
                self._ask(str(text), temp)
                temp.replace(path)
            finally:
                temp.unlink(missing_ok=True)
            self.new_clips += 1
        return SpeechClip(path, wav_seconds(path))

    def _ask(self, text: str, out: Path) -> None:
        if self._child is None:
            transcript = (self._folder / TRANSCRIPT).read_text(encoding="utf-8").strip()
            self._child = QwenChild(
                self._root,
                self._voice,
                self._work,
                {
                    "mode": "narrate",
                    "reference": str(self._folder / REFERENCE),
                    "transcript": transcript,
                    "x_vector_only": self._voice.x_vector_only,
                },
                self._model,
            )
        reply = self._child.ask(
            {
                "text": text,
                "language": self._voice.language,
                "out": str(out),
                "seed": self._voice.seed,
                "max_new_tokens": self._voice.max_new_tokens,
                "sampling": {name: getattr(self._voice, name) for name in QWEN_SAMPLING_NAMES},
            }
        )
        self.peak_vram_mb = max(self.peak_vram_mb, reply.get("peak_vram_mb", 0))

    def close(self) -> None:
        if self._child is not None:
            self._child.close()
            self._child = None


def local_qwen_synth(root: Path, voice: QwenVoiceSettings) -> QwenSpeechSynth:
    """The synth with the project's cache and work folders."""
    return QwenSpeechSynth(root, root / "cache" / "tts_qwen", voice, root / "work" / "voice")
