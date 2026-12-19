"""The custom narrator voice (run 11 slice b): recipe in the cache key, consent and model gates,
the audition. No model runs here: how the voice sounds is the owner's ear at stop B."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kdp_longform.application.speech import SpeechClip, custom_cache_key
from kdp_longform.infrastructure.chatterbox_synth import (
    checked_model_folder,
    require_consent,
)
from kdp_longform.infrastructure.config import ConfigError, load_audio_settings, load_custom_voice
from kdp_longform.infrastructure.licensed_files import AssetLicenceError
from kdp_longform.infrastructure.voice_audition import audition, read_lines
from kdp_longform.infrastructure.wav_files import read_wav, write_wav

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "config" / "voice_custom.toml"
INPUTS = {"owner": "a" * 64, "friend": "b" * 64}
SIGNED = "Signature: I agree\nSignature: I agree\n"


def test_the_shipped_config_loads_with_the_picked_narrator(monkeypatch):
    monkeypatch.delenv("KDP_VOICE_ENGINE", raising=False)  # a cloud session may set it
    voice = load_custom_voice(CONFIG)
    assert 0 <= voice.friend_weight <= 1 and 0.0 in voice.audition_weights
    assert load_audio_settings(ROOT / "config" / "audio.toml").voice.engine == "qwen"  # owner pick


@pytest.mark.parametrize(
    "change",
    [
        {"friend_weight": 0.31},
        {"exaggeration": 0.6},
        {"cfg_weight": 0.4},
        {"temperature": 0.9},
        {"seed": 8},
        {"model_sha256": {"ve.safetensors": "c" * 64}},
    ],
)
def test_every_recipe_part_changes_the_cache_key(change):
    voice = load_custom_voice(CONFIG)
    base = custom_cache_key("Hello.", voice, INPUTS, "chatterbox 0.1.7")
    assert custom_cache_key("Hello.", replace(voice, **change), INPUTS, "chatterbox 0.1.7") != base


def test_the_text_the_references_and_the_package_version_change_the_key():
    voice = load_custom_voice(CONFIG)
    base = custom_cache_key("Hello.", voice, INPUTS, "chatterbox 0.1.7")
    assert custom_cache_key("Hello!", voice, INPUTS, "chatterbox 0.1.7") != base
    assert (
        custom_cache_key("Hello.", voice, {**INPUTS, "friend": "d" * 64}, "chatterbox 0.1.7")
        != base
    )
    assert custom_cache_key("Hello.", voice, INPUTS, "chatterbox 0.1.8") != base
    assert custom_cache_key("Hello.", voice, INPUTS, "chatterbox 0.1.7") == base  # and is stable


def test_a_voice_with_no_consent_file_is_refused(tmp_path):
    with pytest.raises(AssetLicenceError, match="no consent"):
        require_consent(tmp_path, "consent.txt")


@pytest.mark.parametrize("text", ["", "Signature: I agree\n", "Signature: I agree\nSignature:\n"])
def test_a_consent_file_that_is_not_signed_by_both_is_refused(tmp_path, text):
    (tmp_path / "consent.txt").write_text(text, encoding="utf-8")
    with pytest.raises(AssetLicenceError, match="not signed"):
        require_consent(tmp_path, "consent.txt")


def test_a_signed_consent_file_passes(tmp_path):
    (tmp_path / "consent.txt").write_text(SIGNED, encoding="utf-8")
    require_consent(tmp_path, "consent.txt")


def test_a_model_file_with_the_wrong_hash_is_refused(tmp_path):
    voice = replace(load_custom_voice(CONFIG), model_folder="m", model_sha256={"w.bin": "0" * 64})
    folder = tmp_path / "m"
    folder.mkdir()
    (folder / "w.bin").write_bytes(b"not the pinned file")
    (folder / "LICENCES.toml").write_text(
        '[[file]]\npath = "w.bin"\nlicence = "l"\nsource = "s"\ncommercial_use = true\n'
        'accessed = "2026-12-07"\n',
        encoding="utf-8",
    )
    with pytest.raises(AssetLicenceError, match="SHA-256"):
        checked_model_folder(tmp_path, voice)


def test_a_model_file_with_no_licence_entry_is_refused(tmp_path):
    voice = replace(load_custom_voice(CONFIG), model_folder="m", model_sha256={"w.bin": "0" * 64})
    (tmp_path / "m").mkdir()
    (tmp_path / "m" / "LICENCES.toml").write_text("", encoding="utf-8")
    with pytest.raises(AssetLicenceError, match="no entry"):
        checked_model_folder(tmp_path, voice)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("friend_weight = 0.3", "friend_weight = 1.5", "friend_weight"),
        ('owner_reference = "voice_1/good evening.m4a"', 'owner_reference = "../x.m4a"', "inside"),
        ("temperature = 0.8", "temperature = 0", "out of range"),
        ("seed = 7", "seed = 7.5", "whole"),
        ("audition_weights = [0.0, 0.3, 0.5, 1.0]", "audition_weights = [2]", "audition_weights"),
        ("model_sha256 = {", 'model_sha256 = { "x y" = "nope", ', "plain name"),
    ],
)
def test_a_bad_custom_voice_config_is_refused(tmp_path, old, new, expected):
    text = CONFIG.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "voice_custom.toml"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_custom_voice(path)


class FakeSynth:
    def __init__(self, folder: Path, level: float, rate: int) -> None:
        self._folder, self._level, self._rate = folder, level, rate

    def clip(self, text: str) -> SpeechClip:
        path = self._folder / f"{len(text)}.wav"
        write_wav(path, np.full(self._rate // 2, self._level), self._rate)
        return SpeechClip(path, 0.5)


def test_read_lines_skips_comments_and_blank_lines():
    assert read_lines("# note\n\nOne.\n  Two.  \n#x\n") == ["One.", "Two."]
    assert (
        len(read_lines((ROOT / "config" / "voice_audition.txt").read_text(encoding="utf-8"))) == 10
    )


def test_the_audition_renders_the_same_lines_in_every_voice(tmp_path):
    rate = 1000
    voices = {"a": FakeSynth(tmp_path, 0.1, rate), "b": FakeSynth(tmp_path, 0.2, rate)}
    joined = audition(voices, ["One.", "Three"], tmp_path / "out", rate)
    assert [path.name for path in joined] == ["a.wav", "b.wav"]
    for name in ("a", "b"):
        assert sorted(path.name for path in (tmp_path / "out" / name).iterdir()) == [
            "01.wav",
            "02.wav",
        ]
    assert read_wav(joined[1], rate).size == 2 * (rate // 2 + 800)


def test_humanized_adds_breath_before_long_lines_and_varies_gaps():
    from kdp_longform.domain.settings import NarrationSettings
    from kdp_longform.infrastructure.voice_audition import humanized

    mix = replace(
        load_audio_settings(ROOT / "config" / "audio.toml").mix,
        sample_rate=1000,
        breath_min_line_s=1.0,
        breath_db=0.0,
        breath_gap_s=0.1,
        voice_db=0.0,
        room_db=-120.0,
    )
    narration = NarrationSettings(lead_s=1.0, gap_s=0.5, tail_s=0.0, nudge_at=0.5, gap_jitter=0.3)
    short, long_line = np.full(500, 0.5, np.float32), np.full(1500, 0.5, np.float32)
    breath = np.full(200, 0.2, np.float32)
    track = humanized([("a", short), ("b", long_line)], [breath], None, mix, narration)
    # Lead 1.0 s, short line, then a gap, then breath (200) + 100 gap + line (1500).
    assert track[1000:1500].min() == pytest.approx(0.5)
    breath_at = int(np.argmax(np.isclose(track, 0.2)))
    assert breath_at > 1500 + 350  # after the short line and a gap of 0.5 s +- 30 %
    assert track[breath_at + 300] == pytest.approx(0.5)  # the long line follows its breath
    assert humanized([("a", short)], [breath], None, mix, narration).max() == pytest.approx(0.5)
