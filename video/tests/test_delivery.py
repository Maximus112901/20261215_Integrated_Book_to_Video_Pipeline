"""Inline markers and humanized delivery (ADR 0025, amendment 1)."""

import shutil
import wave
from pathlib import Path

import numpy as np
import pytest
from pack_contract.errors import PackError

from kdp_longform.adapters.ffmpeg_commands import stretch_args
from kdp_longform.application.episode_spec import spoken_line
from kdp_longform.application.speech import SpeechClip, estimated_speech_s
from kdp_longform.domain.delivery import delivery_pieces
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
MARKED = "Well, the {pause 300} *lantern* was {slow} never lit."


def test_markers_leave_plain_words_and_pieces():
    plain, chunks = parse_markers(MARKED)
    assert plain == "Well, the lantern was never lit."
    assert chunks == (
        Chunk("Well, the"),
        Chunk("lantern", emphasis=True, pause_before_ms=300),
        Chunk("was"),
        Chunk("never lit.", "slow"),
    )
    assert parse_markers("No marker  here.") == ("No marker  here.", ())
    assert parse_markers("It was *me*.")[1][-1] == Chunk("me.", emphasis=True)


@pytest.mark.parametrize(
    "bad",
    [
        "A *lone star.",
        "An {unknown} marker.",
        "A single { brace.",
        "{pause 300} No words before.",
        "No words after {pause 300}",
        "Too {pause 9999} long.",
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
    marked = marked_line("It was *me*.")
    assert str(marked) == "It was me." and line_id(marked) == line_id("It was me.")
    assert marked != "It was me." and marked != marked_line("*It* was me.")
    assert marked == marked_line("It was *me*.")
    assert hash(marked) == hash(marked_line("It was *me*."))
    paused = marked_line("It was {pause 500} me.")
    assert estimated_speech_s(paused, 180) == pytest.approx(
        estimated_speech_s(str(paused), 180) + 0.5
    )


def test_a_plain_line_needs_no_delivery_until_variation_is_on():
    assert delivery_pieces("A plain line.", PLAIN, native_speed=False) is None
    assert delivery_pieces(Line("A slow line.", 0.9), PLAIN, native_speed=True) is None
    (stretched,) = delivery_pieces(Line("A slow line.", 0.9), PLAIN, native_speed=False)
    assert (stretched.tempo, stretched.line.speed) == (0.9, None)
    once = delivery_pieces("A plain line.", VARIED, native_speed=False)
    assert once == delivery_pieces("A plain line.", VARIED, native_speed=False)
    assert once != delivery_pieces("Another plain line.", VARIED, native_speed=False)
    assert abs(once[0].tempo - 1) <= VARIED.speed_jitter
    assert abs(once[0].pitch_semitones) <= VARIED.pitch_jitter_semitones


def test_the_pieces_follow_the_markers():
    pieces = delivery_pieces(marked_line(MARKED), PLAIN, native_speed=False)
    assert [piece.gain_db for piece in pieces] == [0.0, 3.0, 0.0, 0.0]
    assert [piece.pause_before_ms for piece in pieces] == [0, 300, 0, 0]
    assert [piece.tempo for piece in pieces] == [1.0, 1.0, 1.0, PLAIN.slow_rate]


class ToneVoice:
    """Half a second of tone between two silences for every text."""

    def __init__(self, folder: Path) -> None:
        self.folder, self.asked = folder, []

    def clip(self, text: str) -> SpeechClip:
        self.asked.append(text)
        path = self.folder / f"{len(str(text))}-{len(self.asked)}.wav"
        tone = 0.2 * np.sin(np.linspace(0, 2000, RATE // 2))
        silence = np.zeros(RATE // 4)
        write_wav(path, np.concatenate([silence, tone, silence]).astype(np.float32), RATE)
        return SpeechClip(path, 1.0)


def test_a_line_with_no_marker_goes_to_the_voice_unchanged(tmp_path):
    voice = ToneVoice(tmp_path)
    synth = DeliverySpeechSynth(voice, tmp_path / "out", PLAIN, RATE, native_speed=False)
    assert synth.clip("A plain line.").path.parent == tmp_path
    assert voice.asked == ["A plain line."] and not (tmp_path / "out").exists()


def test_pieces_are_trimmed_at_the_joins_made_louder_and_paused(tmp_path):
    synth = DeliverySpeechSynth(
        ToneVoice(tmp_path), tmp_path / "out", PLAIN, RATE, native_speed=False
    )
    clip = synth.clip(marked_line("One {pause 500} *two* three."))
    samples = read_wav(clip.path, RATE)
    # Three tones of 0.5 s, the outer silences (0.25 s each), 4 kept joins (40 ms) and the pause.
    assert clip.duration_s == pytest.approx(1.5 + 0.5 + 0.16 + 0.5, abs=0.02)
    assert np.abs(samples).max() == pytest.approx(0.2 * 10 ** (3 / 20), abs=0.01)


@pytest.mark.skipif(shutil.which("ffmpeg") is None, reason="needs ffmpeg")
def test_a_slow_line_is_longer(tmp_path):
    synth = DeliverySpeechSynth(
        ToneVoice(tmp_path), tmp_path / "out", PLAIN, RATE, native_speed=False
    )
    clip = synth.clip(Line("A slow line.", 0.8))
    with wave.open(str(clip.path), "rb") as handle:
        assert handle.getframerate() == RATE
    assert clip.duration_s == pytest.approx(1.25, abs=0.08)


def test_the_stretch_command():
    args = stretch_args(Path("in.wav"), Path("out.wav"), 0.9, 12, RATE)
    assert args[args.index("-af") + 1] == "rubberband=tempo=0.9000:pitch=2.000000"
    assert "-nostdin" in args and args[-1] == "out.wav"


def test_delivery_values_out_of_bounds_are_refused(tmp_path):
    text = (ROOT / "config" / "audio.toml").read_text(encoding="utf-8")
    assert load_audio_settings(ROOT / "config" / "audio.toml").delivery == PLAIN
    path = tmp_path / "audio.toml"
    path.write_text(text.replace("slow_rate = 0.88", "slow_rate = 0.1"), encoding="utf-8")
    with pytest.raises(ConfigError, match="slow_rate"):
        load_audio_settings(path)
