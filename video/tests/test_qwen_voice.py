"""The designed narrator voice (ADR 0025) without a model: settings, cache key, the model and
profile gates, the child protocol with a fake child, and `voice-narrate` timing."""

import hashlib
import importlib.util
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kdp_longform.application.speech import qwen_cache_key
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.domain.voice_profile import (
    DesignRecord,
    ReferenceRecord,
    VoiceProfile,
    VoiceProfileError,
)
from kdp_longform.infrastructure import qwen_synth
from kdp_longform.infrastructure.chatterbox_synth import VoiceError
from kdp_longform.infrastructure.config import ConfigError, load_audio_settings, load_qwen_settings
from kdp_longform.infrastructure.licensed_files import AssetLicenceError
from kdp_longform.infrastructure.profile_files import write_profile
from kdp_longform.infrastructure.qwen_child import checked_qwen_folder
from kdp_longform.infrastructure.voice_narrate import narrate
from kdp_longform.infrastructure.wav_files import read_wav, wav_seconds, write_wav

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "voice_qwen.toml"


def test_the_shipped_config_loads_with_the_picked_narrator(monkeypatch):
    monkeypatch.delenv("KDP_VOICE_ENGINE", raising=False)  # a cloud session may set it
    voice, design = load_qwen_settings(CONFIG)
    assert voice.design_dtype == "float16" and voice.attention in ("sdpa", "eager")
    assert "flash" not in voice.attention and design.prompt and design.sample_line
    assert load_audio_settings(ROOT / "config" / "audio.toml").voice.engine == "qwen"  # owner pick


def test_the_engine_variable_swaps_the_voice_and_an_unknown_name_is_refused(monkeypatch):
    audio_config = ROOT / "config" / "audio.toml"
    monkeypatch.setenv("KDP_VOICE_ENGINE", "kokoro")
    assert load_audio_settings(audio_config).voice.engine == "kokoro"
    monkeypatch.setenv("KDP_VOICE_ENGINE", "siri")
    with pytest.raises(ConfigError, match="engine must be"):
        load_audio_settings(audio_config)


@pytest.mark.parametrize(
    "old, new",
    [
        ('design_dtype = "float16"', 'design_dtype = "bfloat16"'),
        ('narrate_dtype = "float32"', 'narrate_dtype = "float64"'),
        ('attention = "sdpa"', 'attention = "flash_attention_2"'),
        ('profile = "audiobook-seed11-f1"', 'profile = "../x"'),
        ('python = "work/qwen_env/Scripts/python.exe"', 'python = "../python.exe"'),
        ("max_new_tokens = 1024", "max_new_tokens = 0"),
        ("seed = 7\nmax_new_tokens", 'seed = "7"\nmax_new_tokens'),
        ('prompt = "A calm', 'prompt = "  "\n# A calm'),
        ("x_vector_only = false", 'x_vector_only = "no"'),
        ("\ntemperature = 0.9", "\ntemperature = 3.0"),
        ("top_p = 1.0", "top_p = 0.0"),
        ("top_k = 50", "top_k = 2.5"),
    ],
)
def test_a_bad_value_in_the_voice_config_is_refused(tmp_path, old, new):
    text = CONFIG.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "voice_qwen.toml"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_qwen_settings(path)


def test_an_unknown_key_or_a_bad_hash_in_the_voice_config_is_refused(tmp_path):
    text = CONFIG.read_text(encoding="utf-8")
    path = tmp_path / "voice_qwen.toml"
    path.write_text(text.replace("[design]", "[design]\nextra = 1"), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_qwen_settings(path)
    voice, _ = load_qwen_settings(CONFIG)
    first = next(iter(voice.narrate_model_sha256))
    path.write_text(text.replace(voice.narrate_model_sha256[first], "xyz", 1), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_qwen_settings(path)


def test_the_hashes_in_the_config_name_each_file_of_both_models():
    voice, _ = load_qwen_settings(CONFIG)
    for hashes in (voice.design_model_sha256, voice.narrate_model_sha256):
        assert "model.safetensors" in hashes and "speech_tokenizer/model.safetensors" in hashes


@pytest.mark.parametrize(
    "change",
    [
        {"narrate_dtype": "float16"},
        {"attention": "eager"},
        {"language": "French"},
        {"seed": 8},
        {"max_new_tokens": 512},
        {"narrate_model_sha256": {"model.safetensors": "c" * 64}},
        {"x_vector_only": True},
        {"temperature": 0.6},
        {"subtalker_temperature": 0.6},
        {"top_p": 0.8},
        {"top_k": 20},
    ],
)
def test_every_recipe_part_changes_the_cache_key(change):
    voice, _ = load_qwen_settings(CONFIG)
    base = qwen_cache_key("Hello.", voice, "a" * 64, "qwen-tts 0.1.1")
    assert qwen_cache_key("Hello.", replace(voice, **change), "a" * 64, "qwen-tts 0.1.1") != base


def test_the_text_the_reference_and_the_package_version_change_the_key():
    voice, _ = load_qwen_settings(CONFIG)
    base = qwen_cache_key("Hello.", voice, "a" * 64, "qwen-tts 0.1.1")
    assert qwen_cache_key("Hello!", voice, "a" * 64, "qwen-tts 0.1.1") != base
    assert qwen_cache_key("Hello.", voice, "b" * 64, "qwen-tts 0.1.1") != base
    assert qwen_cache_key("Hello.", voice, "a" * 64, "qwen-tts 0.1.2") != base
    # The design model and the profile id do not change how a line sounds, so not the key.
    assert (
        qwen_cache_key("Hello.", replace(voice, profile="other"), "a" * 64, "qwen-tts 0.1.1")
        == base
    )
    assert (
        qwen_cache_key("Hello.", replace(voice, design_dtype="float32"), "a" * 64, "qwen-tts 0.1.1")
        == base
    )


def licensed_model(models: Path, folder: str, name: str, content: bytes) -> dict[str, str]:
    path = models / folder
    path.mkdir(parents=True)
    (path / name).write_bytes(content)
    (path / "LICENCES.toml").write_text(
        f'[[file]]\npath = "{name}"\nlicence = "Apache-2.0"\nsource = "x"\n'
        'commercial_use = true\naccessed = "2026-12-16"\n',
        encoding="utf-8",
    )
    return {name: hashlib.sha256(content).hexdigest()}


def test_a_model_file_needs_its_licence_entry_and_its_hash(tmp_path):
    models = tmp_path / "models"
    hashes = licensed_model(models, "voice/m", "model.safetensors", b"weights")
    assert checked_qwen_folder(models, "voice/m", hashes) == models / "voice/m"
    with pytest.raises(AssetLicenceError, match="SHA-256"):
        checked_qwen_folder(models, "voice/m", {"model.safetensors": "0" * 64})
    with pytest.raises(AssetLicenceError, match="no entry"):
        checked_qwen_folder(models, "voice/m", {"other.bin": "0" * 64})
    (models / "voice/m" / "model.safetensors").write_bytes(b"changed")
    with pytest.raises(AssetLicenceError, match="SHA-256"):
        checked_qwen_folder(models, "voice/m", hashes)


class FakeChild:
    """Stands in for the worker: writes a 1 s tone and records each request."""

    started: list[dict] = []
    requests: list[dict] = []
    closed = 0

    def __init__(self, root, voice, work, setup, model):
        FakeChild.started.append({"setup": setup, "model": model})

    def ask(self, request: dict) -> dict:
        FakeChild.requests.append(request)
        write_wav(Path(request["out"]), np.full(24000, 0.1, dtype=np.float32), 24000)
        return {"ok": True}

    def close(self) -> None:
        FakeChild.closed += 1


def make_root(tmp_path: Path, voice):
    """A project root with a signed profile, the narration model and a fake child."""
    models = tmp_path / "input" / "models"
    hashes = licensed_model(models, voice.narrate_model_folder, "model.safetensors", b"weights")
    folder = tmp_path / "input" / "voices" / "profiles" / "warm"
    folder.mkdir(parents=True)
    write_wav(folder / "reference.wav", np.full(24000, 0.2, dtype=np.float32), 24000)
    digest = hashlib.sha256((folder / "reference.wav").read_bytes()).hexdigest()
    profile = VoiceProfile(
        "designed",
        "warm",
        "2026-12-16",
        DesignRecord("m", "A calm voice.", "Good evening.", 7, "English"),
        ReferenceRecord(digest, 1.0, 24000),
    )
    write_profile(folder, profile, "Good evening.")
    return replace(voice, profile="warm", narrate_model_sha256=hashes)


@pytest.fixture
def fake_child(monkeypatch):
    FakeChild.started, FakeChild.requests, FakeChild.closed = [], [], 0
    monkeypatch.setattr(qwen_synth, "QwenChild", FakeChild)
    monkeypatch.setattr(qwen_synth, "package_version", lambda root, voice: "qwen-tts 0.1.1")


def test_a_line_is_spoken_once_and_then_read_from_the_cache(tmp_path, fake_child):
    voice, _ = load_qwen_settings(CONFIG)
    voice = make_root(tmp_path, voice)
    synth = qwen_synth.QwenSpeechSynth(tmp_path, tmp_path / "cache", voice, tmp_path / "work")
    first = synth.clip("Ten seconds.")
    second = synth.clip("Ten seconds.")
    assert first.path == second.path and first.duration_s == pytest.approx(1.0)
    assert len(FakeChild.requests) == 1 and synth.new_clips == 1
    request = FakeChild.requests[0]
    assert request["language"] == voice.language and request["seed"] == voice.seed
    setup = FakeChild.started[0]["setup"]
    assert setup["mode"] == "narrate" and setup["transcript"] == "Good evening."
    assert setup["reference"].endswith("reference.wav")
    assert setup["x_vector_only"] is False
    assert request["sampling"] == {
        "temperature": 0.9,
        "subtalker_temperature": 0.9,
        "top_p": 1.0,
        "top_k": 50,
    }
    synth.close()
    assert FakeChild.closed == 1


def test_the_default_narration_values_keep_the_key_of_older_clips():
    voice, _ = load_qwen_settings(CONFIG)
    before_amendment_5 = [
        "Hello.",
        "qwen-tts 0.1.1",
        sorted(voice.narrate_model_sha256.items()),
        "a" * 64,
        voice.narrate_dtype,
        voice.attention,
        voice.language,
        voice.seed,
        voice.max_new_tokens,
    ]
    old_key = hashlib.sha256(
        json.dumps(before_amendment_5, ensure_ascii=False).encode("utf-8")
    ).hexdigest()
    assert qwen_cache_key("Hello.", voice, "a" * 64, "qwen-tts 0.1.1") == old_key


def test_the_worker_passes_only_the_named_sampling_options():
    spec = importlib.util.spec_from_file_location(
        "qwen_worker", ROOT / "scripts" / "voice" / "qwen_worker.py"
    )
    worker = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(worker)
    assert worker.sampling_options({"sampling": {"top_k": 20}}) == {"top_k": 20}
    assert worker.sampling_options({}) == {}
    with pytest.raises(ValueError, match="max_new_tokens"):
        worker.sampling_options({"sampling": {"max_new_tokens": 9}})


def test_a_failed_line_leaves_no_clip_in_the_cache(tmp_path, fake_child, monkeypatch):
    def failing(self, request):
        Path(request["out"]).write_bytes(b"half")
        raise VoiceError("the voice process failed")

    monkeypatch.setattr(FakeChild, "ask", failing)
    voice, _ = load_qwen_settings(CONFIG)
    voice = make_root(tmp_path, voice)
    synth = qwen_synth.QwenSpeechSynth(tmp_path, tmp_path / "cache", voice, tmp_path / "work")
    with pytest.raises(VoiceError):
        synth.clip("Ten seconds.")
    assert list((tmp_path / "cache").glob("*")) == []


def test_the_synth_needs_a_profile_a_matching_wav_and_the_model(tmp_path, fake_child):
    voice, _ = load_qwen_settings(CONFIG)
    with pytest.raises(ValueError, match="design a voice first"):
        qwen_synth.QwenSpeechSynth(
            tmp_path, tmp_path / "c", replace(voice, profile=""), tmp_path / "w"
        )
    voice = make_root(tmp_path, voice)
    reference = tmp_path / "input/voices/profiles/warm/reference.wav"
    reference.write_bytes(reference.read_bytes() + b"x")
    with pytest.raises(ValueError, match="sha256"):
        qwen_synth.QwenSpeechSynth(tmp_path, tmp_path / "c", voice, tmp_path / "w")


class FixedSynth:
    def __init__(self, folder: Path, seconds: dict[str, float]) -> None:
        self.folder, self.seconds = folder, seconds

    def clip(self, text: str):
        from kdp_longform.application.speech import SpeechClip

        path = self.folder / f"{abs(hash(text))}.wav"
        write_wav(path, np.full(round(self.seconds[text] * 24000), 0.1, dtype=np.float32), 24000)
        return SpeechClip(path, self.seconds[text])


def test_narrate_writes_numbered_wavs_a_merged_track_and_matching_timestamps(tmp_path):
    lines = ["One.", "Two two.", "Three."]
    lengths = {"One.": 1.0, "Two two.": 2.5, "Three.": 0.5}
    narration = NarrationSettings(
        lead_s=0.3,
        gap_s=0.8,
        gap_jitter=0.0,
        **{
            key: value
            for key, value in vars(
                load_audio_settings(ROOT / "config" / "audio.toml").narration
            ).items()
            if key not in ("lead_s", "gap_s", "gap_jitter")
        },
    )
    files = narrate(FixedSynth(tmp_path, lengths), lines, tmp_path / "out", 24000, narration)
    assert [path.name for path in files] == [
        "01.wav",
        "02.wav",
        "03.wav",
        "merged.wav",
        "timestamps.json",
    ]
    stamps = json.loads((tmp_path / "out" / "timestamps.json").read_text(encoding="utf-8"))
    merged_s = wav_seconds(tmp_path / "out" / "merged.wav")
    assert stamps["total_s"] == pytest.approx(merged_s, abs=0.01)
    for entry, line in zip(stamps["lines"], lines, strict=True):
        assert entry["text"] == line
        assert entry["end_s"] - entry["start_s"] == pytest.approx(lengths[line], abs=0.01)
    # The merged track holds each line where the stamp says, and silence in the gaps.
    track = read_wav(tmp_path / "out" / "merged.wav", 24000)
    second = stamps["lines"][1]
    middle = track[
        round((second["start_s"] + 0.1) * 24000) : round((second["end_s"] - 0.1) * 24000)
    ]
    assert np.all(np.abs(middle) > 0.05)
    gap = track[
        round((stamps["lines"][0]["end_s"] + 0.1) * 24000) : round(
            (second["start_s"] - 0.1) * 24000
        )
    ]
    assert np.all(gap == 0)


def test_a_profile_id_that_climbs_out_of_the_folder_is_refused(tmp_path, fake_child):
    voice, _ = load_qwen_settings(CONFIG)
    with pytest.raises(VoiceProfileError):
        qwen_synth.QwenSpeechSynth(
            tmp_path, tmp_path / "c", replace(voice, profile="../x"), tmp_path
        )
