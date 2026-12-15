"""The Qwen3-TTS child process (ADR 0025). The same pattern as ADR 0013: an isolated
environment, JSON lines on stdin and stdout, no network. One child loads ONE model. To use the
next model, close this child and start another: the exit gives all VRAM back, which a
`del model` inside one process may not."""

import json
import os
import subprocess
from pathlib import Path

from kdp_longform.domain.settings import QwenVoiceSettings
from kdp_longform.infrastructure.chatterbox_synth import VoiceError
from kdp_longform.infrastructure.kokoro_synth import file_sha256
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.segment_renderer import NO_WINDOW

ENGINE = "qwen-tts"


def checked_qwen_folder(models: Path, folder: str, hashes: dict[str, str]) -> Path:
    """The model folder, if every file is listed in its LICENCES.toml and equals its pinned hash."""
    path = models / folder
    licensed = LicensedFolder(path)
    for name, expected in hashes.items():
        if file_sha256(licensed.path(name)) != expected:
            raise AssetLicenceError(
                f"{path / name} does not match the SHA-256 in config/voice_qwen.toml"
            )
    return path


def qwen_python(root: Path, voice: QwenVoiceSettings) -> Path:
    python = root / voice.python
    if not python.is_file():
        raise VoiceError(f"the voice environment is missing: {python}")
    return python


def package_version(root: Path, voice: QwenVoiceSettings) -> str:
    done = subprocess.run(
        [
            str(qwen_python(root, voice)),
            "-I",
            "-c",
            f"import importlib.metadata as m;print(m.version('{ENGINE}'))",
        ],
        capture_output=True,
        text=True,
        stdin=subprocess.DEVNULL,
        creationflags=NO_WINDOW,
    )
    return f"{ENGINE} {done.stdout.strip() or 'unknown'}"


class QwenChild:
    """One child with one loaded model. `ask` sends one request and waits for its reply."""

    def __init__(
        self, root: Path, voice: QwenVoiceSettings, work: Path, setup: dict, model: Path
    ) -> None:
        work.mkdir(parents=True, exist_ok=True)
        self._log = (work / "qwen_worker.log").open("ab")
        self._child = subprocess.Popen(
            [str(qwen_python(root, voice)), "-I", str(root / voice.worker)],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=self._log,
            text=True,
            # No network, and no model download by a library: files come from disk only.
            env={**os.environ, "HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"},
            creationflags=NO_WINDOW,
        )
        self._send(
            {
                **setup,
                "model_dir": str(model),
                "dtype": voice.design_dtype if setup["mode"] == "design" else voice.narrate_dtype,
                "attention": voice.attention,
            }
        )
        self._receive()

    def _send(self, message: dict) -> None:
        assert self._child.stdin is not None
        self._child.stdin.write(json.dumps(message) + "\n")
        self._child.stdin.flush()

    def _receive(self) -> dict:
        assert self._child.stdout is not None
        line = self._child.stdout.readline()
        if not line:
            raise VoiceError("the voice process ended: see work/.../qwen_worker.log")
        reply = json.loads(line)
        if not reply.get("ok"):
            raise VoiceError(f"the voice process failed: {reply.get('error')}")
        return reply

    def ask(self, request: dict) -> dict:
        self._send(request)
        return self._receive()

    def close(self) -> None:
        if self._child.stdin is not None and not self._child.stdin.closed:
            self._child.stdin.close()
            try:
                self._child.wait(timeout=60)
            except subprocess.TimeoutExpired:
                self._child.kill()  # a stuck child must not keep the VRAM
                self._child.wait()
        self._log.close()
