"""Inline markers and humanized delivery (ADR 0025, amendments 1 and 2)."""

import shutil
import wave
from pathlib import Path

import numpy as np
import pytest
from pack_contract.errors import PackError

from kdp_longform.adapters.ffmpeg_commands import stretch_args
from kdp_longform.application.episode_spec import spoken_line
from kdp_longform.application.speech import SpeechClip, estimated_speech_s
from kdp_longform.domain.delivery import delivery_of
from kdp_longform.domain.delivery_markers import MarkerError, marked_line, parse_markers
from kdp_longform.domain.line_id import line_id
from kdp_longform.domain.narration import Chunk, Line
from kdp_longform.domain.settings import DeliverySettings
from kdp_longform.infrastructure.config import ConfigError, load_audio_settings
from kdp_longform.infrastructure.delivery_synth import DeliverySpeechSynth
from kdp_longform.infrastructure.wav_files import read_wav, write_wav

ROOT = Path(__file__).resolve().parents[1]
RATE = 24000
PLAIN, VARIED = DeliverySettings(), DeliverySettings(variation=True)
MARKED = "Well, {pause 300} the *lantern* was lit. {slow} Then it was not."


def test_markers_leave_plain_words_and_parts():
    plain, parts = parse_markers(MARKED)
    assert plain == "Well, the lantern was lit. Then it was not."
    assert parts == (
        Chunk("Well,"),
        Chunk("the lantern was lit.", pause_before_ms=300),
        Chunk("Then it was not.", "slow"),
    )
    assert parse_markers("No marker  here.") == ("No marker  here.", ())
    # Emphasis is accepted and changes nothing, so the line has no part.
    assert parse_markers("It was *me*.") == ("It was me.", ())
    assert parse_markers("{slow} Sit down.")[1] == (Chunk("Sit down.", "slow"),)


@pytest.mark.parametrize(
    "bad",
    [
        "A *lone star.",
        "An {unknown} marker.",
        "A single { brace.",
        "{pause 300} No words before.",
        "No words after, {pause 300}",
        "Too, {pause 9999} long.",
        "The {pause 300} lantern.",
        "It was {slow} never lit.",
        "**",
        "{slow}",
    ],
)
def test_a_bad_marker_is_refused(bad):
    with pytest.raises(MarkerError):
        parse_markers(bad)
    with pytest.raises(PackError):
        spoken_line(bad, "$.lines.outro")


def test_a_marked_line_is_its_words_but_not_the_same_sound():
    marked = marked_line("Wait, {pause 500} it was me.")
    assert str(marked) == "Wait, it was me." and line_id(marked) == line_id("Wait, it was me.")
    assert marked != "Wait, it was me." and marked == marked_line("Wait, {pause 500} it was me.")
    assert hash(marked) == hash(marked_line("Wait, {pause 500} it was me."))
    assert marked_line("It was *me*.") == "It was me."
    assert estimated_speech_s(marked, 180) == pytest.approx(
        estimated_speech_s(str(marked), 180) + 0.5
    )


def test_a_plain_line_needs_no_delivery_until_variation_is_on():
    assert delivery_of("A plain line.", PLAIN, native_speed=False) is None
    assert delivery_of(marked_line("A *plain* line."), PLAIN, native_speed=False) is None
    assert delivery_of(Line("A slow line.", 0.9), PLAIN, native_speed=True) is None
    stretched = delivery_of(Line("A slow line.", 0.9), PLAIN, native_speed=False)
    assert (stretched.tempo, stretched.line.speed) == (0.9, None)
    once = delivery_of("A plain line.", VARIED, native_speed=False)
    assert once == delivery_of("A plain line.", VARIED, native_speed=False)
    assert once != delivery_of("Another plain line.", VARIED, native_speed=False)
    assert abs(once.tempo - 1) <= VARIED.speed_jitter
    assert abs(once.pitch_semitones) <= VARIED.pitch_jitter_semitones


def test_the_changes_follow_the_markers():
    delivery = delivery_of(marked_line(MARKED), PLAIN, native_speed=False)
    assert str(delivery.line) == "Well, the lantern was lit. Then it was not."
    assert [change.pause_ms for change in delivery.changes] == [300, 0]
    assert [change.tempo for change in delivery.changes] == [1.0, PLAIN.slow_rate]
    assert delivery.changes[0].position == pytest.approx(6 / 43)


def tone(seconds):
    return (0.2 * np.sin(np.linspace(0, 4000 * seconds, round(RATE * seconds)))).astype(np.float32)


def quiet(seconds):
    return np.zeros(round(RATE * seconds), dtype=np.float32)


class ToneVoice:
    """The same audio for every text: two words with one silence of `gap` seconds between."""

    def __init__(self, folder: Path, gap: float = 0.2) -> None:
        self.folder, self.gap, self.asked = folder, gap, []

    def clip(self, text: str) -> SpeechClip:
        self.asked.append(str(text))
        path = self.folder / f"voice-{len(self.asked)}.wav"
        write_wav(path, np.concatenate([tone(0.5), quiet(self.gap), tone(0.5)]), RATE)
        return SpeechClip(path, 1.0 + self.gap)


def synth_of(tmp_path, gap=0.2):
    voice = ToneVoice(tmp_path, gap)
    return voice, DeliverySpeechSynth(voice, tmp_path / "out", PLAIN, RATE, native_speed=False)


def test_a_line_with_no_marker_goes_to_the_voice_unchanged(tmp_path):
    voice, synth = synth_of(tmp_path)
    assert synth.clip("A plain line.").path.parent == tmp_path
    assert voice.asked == ["A plain line."] and not (tmp_path / "out").exists()


def test_the_voice_gets_the_whole_line_and_its_silence_grows(tmp_path):
    voice, synth = synth_of(tmp_path)
    clip = synth.clip(marked_line("One two, {pause 800} three."))
    samples = read_wav(clip.path, RATE)
    assert voice.asked == ["One two, three."]
    assert clip.duration_s == pytest.approx(1.8, abs=0.02)
    # Every sample of the speech is still there: only silence went in. A second save of a WAV
    # rounds each sample by at most one step.
    source = read_wav(tmp_path / "voice-1.wav", RATE)
    word = RATE // 2
    assert np.allclose(samples[:word], source[:word], atol=1e-4)
    assert np.allclose(samples[-word:], source[-word:], atol=1e-4)
    assert not samples[word + RATE // 10 : -word - RATE // 10].any()


def test_with_no_silence_the_audio_is_unchanged_and_a_warning_prints(tmp_path, capsys):
    _, synth = synth_of(tmp_path, gap=0.0)
    clip = synth.clip(marked_line("One two, {pause 800} three."))
    source = read_wav(tmp_path / "voice-1.wav", RATE)
    assert np.allclose(read_wav(clip.path, RATE), source, atol=1e-4)
    assert "found no silence" in capsys.readouterr().err


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_slow_applies_from_the_silence_and_a_slow_line_is_longer(tmp_path):
    _, synth = synth_of(tmp_path)
    half = synth.clip(marked_line("One two, {slow} three."))
    assert half.duration_s == pytest.approx(0.6 + 0.6 / PLAIN.slow_rate, abs=0.08)
    whole = synth.clip(Line("A slow line.", 0.8))
    with wave.open(str(whole.path), "rb") as handle:
        assert handle.getframerate() == RATE
    assert whole.duration_s == pytest.approx(1.5, abs=0.08)


def test_the_stretch_command():
    args = stretch_args(Path("in.wav"), Path("out.wav"), 0.9, 12, RATE)
    assert args[args.index("-af") + 1] == "rubberband=tempo=0.9000:pitch=2.000000"
    assert "-nostdin" in args and args[-1] == "out.wav"


def test_delivery_values_out_of_bounds_are_refused(tmp_path):
    text = (ROOT / "config" / "audio.toml").read_text(encoding="utf-8")
    configured = DeliverySettings(
        variation=False,
        pace=1.0,
        exclaim_tempo=1.0,
        ellipsis_tempo=1.0,
        speed_jitter=0.07,
        slow_rate=1.0,
        fast_rate=1.0,
    )
    assert load_audio_settings(ROOT / "config" / "audio.toml").delivery == configured
    path = tmp_path / "audio.toml"
    path.write_text(text.replace("slow_rate = 1.0", "slow_rate = 0.1"), encoding="utf-8")
    with pytest.raises(ConfigError, match="slow_rate"):
        load_audio_settings(path)


def test_the_shipped_config_leaves_an_unmarked_line_as_the_voice_made_it():
    shipped = load_audio_settings(ROOT / "config" / "audio.toml").delivery
    for text in ("Plain.", "Found!", "Or so..."):
        assert delivery_of(text, shipped, native_speed=False) is None


def test_pace_and_ending_change_the_speed_but_not_for_a_native_speed_voice():
    paced = DeliverySettings(pace=1.1, exclaim_tempo=1.05, ellipsis_tempo=0.9)
    for text, tempo in (("Plain.", 1.1), ("Found!", 1.155), ("Or so...", 0.99)):
        assert delivery_of(text, paced, native_speed=False).tempo == tempo
        assert delivery_of(text, paced, native_speed=True) is None
