"""Smoke test of the designed voice on the real GPU (ADR 0025): CUDA, one short WAV from each
model (design in float16, narration in float32), one model at a time. It needs a GPU, the
isolated environment and both model folders, and it skips when any is missing. It loads about
7 GB of weights, so it also needs `RUN_GPU_SMOKE=1`: the default gate never runs a model.
Run it with:

    $env:RUN_GPU_SMOKE = "1"; uv run pytest tests/test_qwen_smoke.py -q -s
"""

import os
import shutil
import wave
from pathlib import Path

import numpy as np
import pytest

from kdp_longform.infrastructure.config import load_qwen_settings
from kdp_longform.infrastructure.qwen_child import QwenChild, checked_qwen_folder

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "voice_qwen.toml"
SHORT_TOKENS = 200  # about 16 s of audio at 12.5 codes per second: enough for one short line


def smoke_ready() -> str:
    """The reason to skip, or an empty string."""
    if os.environ.get("RUN_GPU_SMOKE") != "1":
        return "set RUN_GPU_SMOKE=1 to load the models"
    if shutil.which("nvidia-smi") is None:
        return "no NVIDIA GPU"
    voice, _ = load_qwen_settings(CONFIG)
    if not (ROOT / voice.python).is_file():
        return "the isolated environment work/qwen_env is missing"
    models = ROOT / "input" / "models"
    for folder in (voice.design_model_folder, voice.narrate_model_folder):
        if not (models / folder / "LICENCES.toml").is_file():
            return f"model folder {folder} is missing"
    return ""


pytestmark = pytest.mark.skipif(bool(smoke_ready()), reason=smoke_ready() or "ready")


def read_float_wav(path: Path) -> tuple[np.ndarray, int]:
    with wave.open(str(path)) as handle:
        rate, frames = handle.getframerate(), handle.readframes(handle.getnframes())
    return np.frombuffer(frames, dtype="<i2").astype(np.float32) / 32768.0, rate


def test_each_model_makes_one_short_finite_wav_on_cuda(tmp_path):
    voice, design = load_qwen_settings(CONFIG)
    models = ROOT / "input" / "models"
    work = tmp_path / "work"
    sample = tmp_path / "sample.wav"

    designer = checked_qwen_folder(models, voice.design_model_folder, voice.design_model_sha256)
    child = QwenChild(ROOT, voice, work, {"mode": "design"}, designer)
    try:
        first = child.ask(
            {
                "text": design.sample_line,
                "instruct": design.prompt,
                "language": voice.language,
                "out": str(sample),
                "seed": design.seed,
                "max_new_tokens": SHORT_TOKENS,
            }
        )
    finally:
        child.close()
    samples, rate = read_float_wav(sample)
    assert rate == 24000 and samples.size > 0 and np.isfinite(samples).all()
    assert np.abs(samples).max() > 0.01
    print(f"design: {samples.size / rate:.1f} s, peak VRAM {first['peak_vram_mb']} MB")

    narrator = checked_qwen_folder(models, voice.narrate_model_folder, voice.narrate_model_sha256)
    setup = {"mode": "narrate", "reference": str(sample), "transcript": design.sample_line}
    child = QwenChild(ROOT, voice, work, setup, narrator)
    spoken = tmp_path / "line.wav"
    try:
        second = child.ask(
            {
                "text": "Ten seconds on the clock.",
                "language": voice.language,
                "out": str(spoken),
                "seed": voice.seed,
                "max_new_tokens": SHORT_TOKENS,
            }
        )
    finally:
        child.close()
    samples, rate = read_float_wav(spoken)
    assert rate == 24000 and np.isfinite(samples).all() and np.abs(samples).max() > 0.01
    print(f"narrate: {samples.size / rate:.1f} s, peak VRAM {second['peak_vram_mb']} MB")
    assert second["peak_vram_mb"] < 6000
