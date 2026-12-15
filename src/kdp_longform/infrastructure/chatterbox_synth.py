"""The custom narrator voice (run 11 slice b): Chatterbox in an isolated environment.

The model runs in `work/voice_env/` as a child process (`scripts/voice/chatterbox_worker.py`), so
no package of it enters the main project. The child gets no network: HF_HUB_OFFLINE=1. The model
loads once for all lines of a run, not once per line.
"""

import dataclasses
import json
import os
import subprocess
from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import decode_args
from kdp_longform.application.speech import SpeechClip, custom_cache_key
from kdp_longform.domain.settings import CustomVoiceSettings
from kdp_longform.infrastructure.kokoro_synth import file_sha256
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW
from kdp_longform.infrastructure.wav_files import wav_seconds

ENGINE = "chatterbox"
REFERENCE_RATE = 24000


class VoiceError(RuntimeError):
    pass


def require_consent(voices: Path, consent_file: str) -> None:
    """The friend's recording is used only with their written statement on file. The statement
    needs a signature line for both people, with text after it."""
    path = voices / consent_file
    try:
        text = path.read_text(encoding="utf-8")
    except OSError as error:
        raise AssetLicenceError(
            f"no consent statement at {path}: the friend's voice is not used"
        ) from error
    signatures = [
        line.split(":", 1)[1].strip()
        for line in text.splitlines()
        if line.strip().startswith("Signature:")
    ]
    if len(signatures) < 2 or not all(signatures):
        raise AssetLicenceError(
            f"{path} is not signed by both people: the friend's voice is not used"
        )


def checked_model_folder(models: Path, voice: CustomVoiceSettings) -> Path:
    """The model folder, if every file is listed in its LICENCES.toml and equals its pinned hash."""
    folder = models / voice.model_folder
    licensed = LicensedFolder(folder)
    for name, expected in voice.model_sha256.items():
        if file_sha256(licensed.path(name)) != expected:
            raise AssetLicenceError(
                f"{folder / name} does not match the SHA-256 in config/voice_custom.toml"
            )
    return folder


class ChatterboxSpeechSynth:
    """One cached WAV per line. The child process starts only when a line is not cached."""

    def __init__(self, root: Path, cache: Path, voice: CustomVoiceSettings, work: Path) -> None:
        self._root, self._cache, self._voice, self._work = root, cache, voice, work
        voices = root / "input" / "voices"
        # Checked even when every line is cached, so a missing consent or model always fails.
        require_consent(voices, voice.consent_file)
        self._model = checked_model_folder(root / "input" / "models", voice)
        self._references = {
            "owner": voices / voice.owner_reference,
            "friend": voices / voice.friend_reference,
        }
        for path in self._references.values():
            if not path.is_file():
                raise AssetLicenceError(f"reference recording {path} is missing")
        self._inputs = {name: file_sha256(path) for name, path in self._references.items()}
        self._version = f"{ENGINE} {self._package_version()}"
        self._child: subprocess.Popen | None = None
        self.new_clips = 0

    def with_friend_weight(self, weight: float) -> "ChatterboxSpeechSynth":
        """The same voice at another blend. Used by `voice-audition`."""
        other = object.__new__(ChatterboxSpeechSynth)
        other.__dict__.update(self.__dict__)
        other._voice = dataclasses.replace(self._voice, friend_weight=weight)
        other._child = None
        other.new_clips = 0
        return other

    def _python(self) -> Path:
        python = self._root / self._voice.python
        if not python.is_file():
            raise VoiceError(f"the voice environment is missing: {python}")
        return python

    def _package_version(self) -> str:
        done = subprocess.run(
            [
                str(self._python()),
                "-c",
                "import importlib.metadata as m;print(m.version('chatterbox-tts'))",
            ],
            capture_output=True,
            text=True,
            stdin=subprocess.DEVNULL,
            creationflags=NO_WINDOW,
        )
        return done.stdout.strip() or "unknown"

    def clip(self, text: str) -> SpeechClip:
        key = custom_cache_key(text, self._voice, self._inputs, self._version)
        path = self._cache / f"{key}.wav"
        if not path.is_file():
            self._cache.mkdir(parents=True, exist_ok=True)
            temp = path.with_suffix(".tmp.wav")
            self._ask(str(text), temp)
            temp.replace(path)
            self.new_clips += 1
        return SpeechClip(path, wav_seconds(path))

    def _start(self) -> subprocess.Popen:
        self._work.mkdir(parents=True, exist_ok=True)
        wavs = {}
        for name, source in self._references.items():
            wav = self._work / f"reference_{name}.wav"
            subprocess.run(
                decode_args(source, wav, REFERENCE_RATE),
                check=True,
                capture_output=True,
                stdin=subprocess.DEVNULL,
                creationflags=NO_WINDOW,
            )
            wavs[name] = str(wav)
        log = (self._work / "voice_worker.log").open("ab")
        child = subprocess.Popen(
            [str(self._python()), str(self._root / self._voice.worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=log,
            text=True,
            env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
            creationflags=NO_WINDOW,
        )
        self._send(child, {"model_dir": str(self._model), **wavs})
        self._receive(child)
        return child

    @staticmethod
    def _send(child: subprocess.Popen, message: dict) -> None:
        assert child.stdin is not None
        child.stdin.write(json.dumps(message) + "\n")
        child.stdin.flush()

    @staticmethod
    def _receive(child: subprocess.Popen) -> dict:
        assert child.stdout is not None
        line = child.stdout.readline()
        if not line:
            raise VoiceError("the voice process ended: see work/.../voice_worker.log")
        reply = json.loads(line)
        if not reply.get("ok"):
            raise VoiceError(f"the voice process failed: {reply.get('error')}")
        return reply

    def _ask(self, text: str, out: Path) -> None:
        if self._child is None:
            self._child = self._start()
        voice = self._voice
        self._send(
            self._child,
            {
                "text": text,
                "out": str(out),
                "friend_weight": voice.friend_weight,
                "exaggeration": voice.exaggeration,
                "cfg_weight": voice.cfg_weight,
                "temperature": voice.temperature,
                "seed": voice.seed,
            },
        )
        self._receive(self._child)

    def close(self) -> None:
        if self._child is not None and self._child.stdin is not None:
            self._child.stdin.close()
            self._child.wait(timeout=30)
            self._child = None
