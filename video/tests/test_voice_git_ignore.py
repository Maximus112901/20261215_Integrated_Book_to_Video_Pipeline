"""Voice profiles, stems, model weights, caches and audio output stay out of git (ADR 0025).
Only the models' LICENCES.toml records are kept. Skipped without git."""

import shutil
import subprocess
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]

pytestmark = pytest.mark.skipif(shutil.which("git") is None, reason="git is not installed")

IGNORED = [
    "input/voices/profiles/warm-storyteller-1/reference.wav",
    "input/voices/profiles/warm-storyteller-1/transcript.txt",
    "input/voices/profiles/warm-storyteller-1/profile.toml",
    "input/voices/stems/some_book/0123456789ab.mp3",
    "input/models/voice/qwen3-tts/base-0.6b/model.safetensors",
    "input/models/voice/qwen3-tts/voicedesign-1.7b/speech_tokenizer/model.safetensors",
    "cache/tts_qwen/abc.wav",
    "cache/tts_stems/abc.wav",
    "work/qwen_env/Scripts/python.exe",
    "work/voice_narrate/warm-storyteller-1/merged.wav",
    "output/some_book/case-001/video.mp4",
]


def is_ignored(path: str) -> bool:
    done = subprocess.run(
        ["git", "check-ignore", "-q", path], cwd=ROOT, capture_output=True, check=False
    )
    return done.returncode == 0


@pytest.mark.parametrize("path", IGNORED)
def test_voice_data_is_ignored_by_git(path):
    assert is_ignored(path), f"{path} must be in .gitignore"


def test_the_model_licence_records_are_kept():
    assert not is_ignored("input/models/voice/qwen3-tts/base-0.6b/LICENCES.toml")
