"""Recorded voice stems (ADR 0025): line to file mapping, measured-duration timing, the limits
on an untrusted file and the track timestamps. No model and no real recording."""

import subprocess
import wave
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kdp_longform.application.narration_track import line_times, timestamps_json
from kdp_longform.application.speech import SpeechClip
from kdp_longform.application.voice_stems import (
    StemError,
    StemSpeechSynth,
    stem_cache_key,
    stem_report,
)
from kdp_longform.domain.line_id import line_id
from kdp_longform.domain.settings import StemSettings
from kdp_longform.infrastructure.config import ConfigError, load_stem_settings
from kdp_longform.infrastructure.kokoro_synth import file_sha256
from kdp_longform.infrastructure.stem_decoder import decode_stem, stem_decode_args
from kdp_longform.infrastructure.wav_files import wav_seconds, write_wav

ROOT = Path(__file__).resolve().parents[1]
SETTINGS = StemSettings("stems", (".wav", ".mp3"), 1_000_000, 10.0, 24000)
LINE = "Good evening, detective."


class FakeFallback:
    def __init__(self, cache: Path) -> None:
        self.cache, self.asked, self.closed = cache, [], False

    def clip(self, text: str) -> SpeechClip:
        self.asked.append(text)
        path = self.cache / "generated.wav"
        write_wav(path, np.zeros(24000, dtype=np.float32), 24000)
        return SpeechClip(path, 1.0)

    def close(self) -> None:
        self.closed = True


def fake_decode(source: Path, out: Path) -> None:
    # A stand-in decoder: the "recording" is a WAV of 2.5 s that the test wrote itself.
    write_wav(out, np.zeros(60000, dtype=np.float32), 24000)


def make_synth(tmp_path: Path, decode=fake_decode):
    folder = tmp_path / "stems"
    folder.mkdir(exist_ok=True)
    fallback = FakeFallback(tmp_path)
    synth = StemSpeechSynth(
        folder, tmp_path / "cache", SETTINGS, fallback, decode, file_sha256, wav_seconds
    )
    return folder, fallback, synth


def test_a_recorded_line_uses_its_stem_and_its_measured_length(tmp_path):
    folder, fallback, synth = make_synth(tmp_path)
    (folder / f"{line_id(LINE)}.wav").write_bytes(b"recording")
    clip = synth.clip(LINE)
    assert clip.duration_s == pytest.approx(2.5) and fallback.asked == []
    assert clip.path.parent == tmp_path / "cache"


def test_a_line_with_no_stem_goes_to_the_generated_voice(tmp_path):
    folder, fallback, synth = make_synth(tmp_path)
    (folder / f"{line_id(LINE)}.wav").write_bytes(b"recording")
    assert synth.clip("Another line.").duration_s == 1.0
    assert fallback.asked == ["Another line."]


def test_an_mp3_stem_is_found_and_two_stems_for_one_line_are_refused(tmp_path):
    folder, _, synth = make_synth(tmp_path)
    (folder / f"{line_id(LINE)}.mp3").write_bytes(b"recording")
    assert synth.clip(LINE).duration_s == pytest.approx(2.5)
    (folder / f"{line_id(LINE)}.wav").write_bytes(b"recording")
    with pytest.raises(StemError, match="more than one"):
        synth.clip(LINE)


def test_a_file_with_another_name_or_type_is_not_a_stem(tmp_path):
    folder, fallback, synth = make_synth(tmp_path)
    (folder / "good evening.wav").write_bytes(b"x")
    (folder / f"{line_id(LINE)}.ogg").write_bytes(b"x")
    synth.clip(LINE)
    assert fallback.asked == [LINE]


def test_a_re_recorded_stem_makes_a_new_clip(tmp_path):
    folder, _, synth = make_synth(tmp_path)
    stem = folder / f"{line_id(LINE)}.wav"
    stem.write_bytes(b"first take")
    first = synth.clip(LINE).path
    stem.write_bytes(b"second take")
    assert synth.clip(LINE).path != first
    assert stem_cache_key(LINE, "a", 24000) != stem_cache_key(LINE, "a", 48000)
    assert stem_cache_key(LINE, "a", 24000) != stem_cache_key("Other.", "a", 24000)


def test_a_failed_decode_leaves_no_clip_and_no_temp_file(tmp_path):
    def failing(source: Path, out: Path) -> None:
        out.write_bytes(b"half")
        raise StemError("not readable audio")

    folder, _, synth = make_synth(tmp_path, failing)
    (folder / f"{line_id(LINE)}.wav").write_bytes(b"x")
    with pytest.raises(StemError):
        synth.clip(LINE)
    assert list((tmp_path / "cache").glob("*")) == []


def test_the_report_names_each_line_and_its_file(tmp_path):
    folder, _, _ = make_synth(tmp_path)
    (folder / f"{line_id(LINE)}.wav").write_bytes(b"x")
    report = stem_report(folder, [LINE, "Other."], SETTINGS.suffixes)
    assert [status.file is not None for status in report] == [True, False]
    assert report[0].line == line_id(LINE)


def test_close_closes_the_generated_voice(tmp_path):
    _, fallback, synth = make_synth(tmp_path)
    synth.close()
    assert fallback.closed


# The decoder: the real ffmpeg on tiny files that the test writes. Skipped without ffmpeg.
def have_ffmpeg() -> bool:
    try:
        return subprocess.run(["ffmpeg", "-version"], capture_output=True).returncode == 0
    except OSError:
        return False


needs_ffmpeg = pytest.mark.skipif(not have_ffmpeg(), reason="ffmpeg is not installed")


def tone(path: Path, seconds: float, rate: int = 16000, channels: int = 1) -> None:
    frames = (np.sin(np.linspace(0, 300, round(seconds * rate))) * 8000).astype("<i2")
    if channels == 2:
        frames = np.repeat(frames, 2)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(channels)
        handle.setsampwidth(2)
        handle.setframerate(rate)
        handle.writeframes(frames.tobytes())


def test_the_decode_arguments_cap_the_length_and_block_other_protocols():
    args = stem_decode_args(Path("in.wav"), Path("out.wav"), SETTINGS)
    assert args[:4] == ["ffmpeg", "-nostdin", "-protocol_whitelist", "file"]
    assert args[args.index("-t") + 1] == "11" and args[-1] == "out.wav"
    assert args[args.index("-ar") + 1] == "24000" and args[args.index("-ac") + 1] == "1"


@needs_ffmpeg
def test_a_stereo_wav_becomes_a_mono_24k_clip(tmp_path):
    source, out = tmp_path / "a.wav", tmp_path / "out.wav"
    tone(source, 1.5, rate=44100, channels=2)
    decode_stem(source, out, SETTINGS)
    with wave.open(str(out)) as handle:
        assert (handle.getnchannels(), handle.getframerate()) == (1, 24000)
    assert wav_seconds(out) == pytest.approx(1.5, abs=0.05)


@needs_ffmpeg
def test_a_stem_that_is_too_long_too_big_or_not_audio_is_refused(tmp_path):
    out = tmp_path / "out.wav"
    long_file = tmp_path / "long.wav"
    tone(long_file, 12.0)
    with pytest.raises(StemError, match="outside 0 to 10"):
        decode_stem(long_file, out, SETTINGS)
    assert not out.exists()
    with pytest.raises(StemError, match="size"):
        decode_stem(long_file, out, replace(SETTINGS, max_bytes=100))
    fake = tmp_path / "fake.wav"
    fake.write_bytes(b"this is text, not audio" * 20)
    with pytest.raises(StemError, match="not readable"):
        decode_stem(fake, out, SETTINGS)
    empty = tmp_path / "empty.wav"
    empty.write_bytes(b"")
    with pytest.raises(StemError, match="size"):
        decode_stem(empty, out, SETTINGS)
    other = tmp_path / "x.ogg"
    other.write_bytes(b"x")
    with pytest.raises(StemError, match="only"):
        decode_stem(other, out, SETTINGS)


def test_the_shipped_stem_config_loads_and_bad_values_are_refused(tmp_path):
    assert load_stem_settings(ROOT / "config" / "voice_stems.toml").suffixes == (".wav", ".mp3")
    base = (ROOT / "config" / "voice_stems.toml").read_text(encoding="utf-8")
    for bad in (
        base.replace('folder = "stems"', 'folder = "../stems"'),
        base.replace('[".wav", ".mp3"]', '["wav"]'),
        base.replace("max_bytes = 20000000", "max_bytes = 0"),
        base.replace("max_seconds = 60.0", "max_seconds = 0"),
        base + "extra = 1\n",
    ):
        path = tmp_path / "bad.toml"
        path.write_text(bad, encoding="utf-8")
        with pytest.raises(ConfigError):
            load_stem_settings(path)


def test_line_times_follow_the_measured_lengths():
    times = line_times(["a", "b", "c"], [1.0, 2.5, 0.5], gap_s=0.8, lead_s=0.3)
    assert [(item.start_s, item.end_s) for item in times] == [(0.3, 1.3), (2.1, 4.6), (5.4, 5.9)]
    data = timestamps_json(times, 6.2)
    assert data["total_s"] == 6.2 and data["lines"][1]["text"] == "b"
    assert data["lines"][2]["number"] == 3


def test_line_times_refuse_a_missing_or_bad_length():
    with pytest.raises(ValueError):
        line_times(["a", "b"], [1.0], 0.8)
    with pytest.raises(ValueError):
        line_times(["a"], [0.0], 0.8)
    with pytest.raises(ValueError):
        line_times(["a"], [1.0], -0.1)
