"""`import-audio`, the sources record, the credit block, two beds and stingers (run 11a)."""

import tomllib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from kdp_longform.application.episode_outputs import music_block
from kdp_longform.domain.episode_plan import Chapter, EpisodePlan, SegmentSpec
from kdp_longform.domain.settings import ImportSettings
from kdp_longform.infrastructure.audio_import import (
    SourcesError,
    import_audio,
    parse_sources,
    prepared,
)
from kdp_longform.infrastructure.audio_mixer import chapter_spans, joined, mix_stems
from kdp_longform.infrastructure.config import load_audio_settings
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.wav_files import read_wav, write_wav

ROOT = Path(__file__).resolve().parents[1]
RATE = 1000
TUNING = ImportSettings(bed_rms=0.2, effect_peak=0.9, silence_db=-40.0)

HEAD = """
licence = "test licence"
commercial_use = true
terms_url = "https://example.test/terms"
terms_accessed = "2026-12-07"
terms_note = "note"
"""
FILE = """
[[file]]
path = "one.wav"
original = "One.mp3"
track = "One"
artist = "Artist"
link = ""
attribution = "Artist - One"
downloaded = "2026-12-06"
"""


def test_a_complete_record_parses():
    record = parse_sources(HEAD + FILE)
    assert record.terms_accessed == "2026-12-07"
    assert record.files[0].attribution == "Artist - One"


def test_link_and_attribution_are_optional_and_default_to_empty():
    text = FILE.replace('link = ""\n', "").replace('attribution = "Artist - One"\n', "")
    source = parse_sources(HEAD + text).files[0]
    assert source.link == "" and source.attribution == ""


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (lambda text: text.replace('track = "One"\n', ""), "missing"),
        (
            lambda text: text.replace('artist = "Artist"', 'artist = "Artist"\nextra = "x"'),
            "unknown",
        ),
        (lambda text: text.replace('track = "One"', 'track = ""'), "empty"),
        (lambda text: text.replace('path = "one.wav"', 'path = "../one.wav"'), "plain name"),
        (lambda text: text.replace('path = "one.wav"', 'path = "one.mp3"'), "plain name"),
        (
            lambda text: text.replace("commercial_use = true", "commercial_use = false"),
            "commercial",
        ),
        (lambda text: text.replace('terms_note = "note"\n', ""), "missing"),
        (lambda text: text.replace('licence = "test licence"', "licence = 5"), "must be text"),
        (lambda text: text + FILE, "twice"),
        (lambda text: text + "not toml [", "TOML"),
    ],
)
def test_a_bad_record_is_refused(change, expected):
    with pytest.raises(SourcesError, match=expected):
        parse_sources(change(HEAD + FILE))


def test_a_record_with_no_file_table_is_refused():
    with pytest.raises(SourcesError, match="missing"):
        parse_sources(HEAD)


def test_prepared_cuts_leading_silence_and_scales():
    quiet = np.zeros(500, dtype=np.float32)
    hit = np.full(200, 0.3, dtype=np.float32)
    effect = prepared(np.concatenate([quiet, hit]), RATE, "effect", TUNING)
    assert effect.size <= 200 + 5 + 1  # the silence is gone but a few ms stay
    assert np.max(np.abs(effect)) == pytest.approx(0.9)
    music = prepared(np.tile(np.array([0.1, -0.1], dtype=np.float32), 500), RATE, "bed", TUNING)
    assert float(np.sqrt(np.mean(music**2))) == pytest.approx(0.2, abs=0.001)


def test_a_silent_file_is_refused():
    with pytest.raises(Exception, match="silent"):
        prepared(np.zeros(100, dtype=np.float32), RATE, "effect", TUNING)


def _fake_decode(source: Path, out: Path, rate: int) -> None:
    write_wav(out, np.concatenate([np.zeros(100), np.full(300, 0.5)]), rate)


def _folder(tmp_path: Path, record: str) -> Path:
    folder = tmp_path / "foley"
    folder.mkdir()
    (folder / "sources.toml").write_text(record, encoding="utf-8")
    (folder / "One.mp3").write_bytes(b"x")  # the fake decoder never reads it
    return folder


def test_import_writes_wav_and_licence_entry_and_keeps_other_entries(tmp_path):
    mix = load_audio_settings(ROOT / "config" / "audio.toml").mix
    mix = type(mix)(**{**mix.__dict__, "sample_rate": RATE})
    folder = _folder(tmp_path, HEAD + FILE)
    (folder / "LICENCES.toml").write_text(
        '[[file]]\npath = "old.wav"\nlicence = "l"\nsource = "s"\ncommercial_use = true\n'
        'accessed = "2026-12-05"\n',
        encoding="utf-8",
    )
    write_wav(folder / "old.wav", np.full(10, 0.1), RATE)
    written = import_audio(folder, mix, TUNING, "effect", _fake_decode)
    assert written == [folder / "one.wav"]
    gate = LicensedFolder(folder)
    assert gate.path("one.wav") == folder / "one.wav"
    assert gate.path("old.wav")  # an entry the record does not list stays
    assert gate.attribution("one.wav") == "Artist - One"
    entries = tomllib.loads((folder / "LICENCES.toml").read_text(encoding="utf-8"))["file"]
    one = next(entry for entry in entries if entry["path"] == "one.wav")
    assert one["accessed"] == "2026-12-07" and one["commercial_use"] is True
    assert not (folder / ".one.wav.decode.wav").exists()
    assert read_wav(folder / "one.wav", RATE).size < 310


def test_import_refuses_a_listed_file_that_is_not_downloaded(tmp_path):
    mix = load_audio_settings(ROOT / "config" / "audio.toml").mix
    folder = _folder(tmp_path, HEAD + FILE)
    (folder / "One.mp3").unlink()
    with pytest.raises(SourcesError, match="missing"):
        import_audio(folder, mix, TUNING, "effect", _fake_decode)


def test_a_file_with_no_entry_is_still_refused(tmp_path):
    folder = tmp_path / "beds"
    folder.mkdir()
    (folder / "LICENCES.toml").write_text("", encoding="utf-8")
    write_wav(folder / "free.wav", np.full(10, 0.1), RATE)
    with pytest.raises(AssetLicenceError, match="no entry"):
        LicensedFolder(folder).path("free.wav")


def test_music_block_credits_each_track_once_and_skips_empty_text():
    text = music_block(["A - One", "", "  ", "B - Two", "A - One"])
    assert text.splitlines() == [
        "Music and sound effects (YouTube Audio Library):",
        "A - One",
        "B - Two",
    ]
    assert music_block(["", " "]) == ""


def test_two_beds_are_joined_with_a_crossfade():
    first, second = np.full(100, 0.2, dtype=np.float32), np.full(100, 0.4, dtype=np.float32)
    both = joined([first, second], 20)
    assert both.size == 180
    assert both[0] == pytest.approx(0.2) and both[-1] == pytest.approx(0.4)
    assert 0.2 < both[90] < 0.4  # inside the seam
    assert joined([first], 20).size == 100


def _plan(chapters, seconds):
    segment = SegmentSpec(0, "case_screen", seconds * 30, "t")
    return EpisodePlan((segment,), tuple(chapters), 30)


def test_chapter_spans_end_at_the_next_chapter_and_at_the_plan():
    plan = _plan([Chapter(0.0, "Opening"), Chapter(2.0, "Solution")], 5)
    assert chapter_spans(plan) == {"Opening": (0.0, 2.0), "Solution": (2.0, 5.0)}


def test_a_stinger_plays_from_its_chapter_and_stops_there(tmp_path):
    mix = load_audio_settings(ROOT / "config" / "audio.toml").mix
    values = {
        **mix.__dict__,
        "sample_rate": RATE,
        "bed_db": -120.0,
        "stinger_db": 0.0,
        "stinger_fade_s": 0.0001,
        "foley_start_s": dict.fromkeys(mix.foley_files, 0.0),
    }
    mix = type(mix)(**values)
    write_wav(tmp_path / "bed.wav", np.full(300, 0.1), RATE)
    write_wav(tmp_path / "sting.wav", np.full(4000, 0.5), RATE)  # longer than its chapter
    plan = _plan([Chapter(0.0, "Opening"), Chapter(2.0, "Solution")], 5)
    paths = mix_stems(
        plan, {}, {}, [tmp_path / "bed.wav"], mix, tmp_path, {"Opening": tmp_path / "sting.wav"}
    )
    rest = read_wav(paths[1], RATE)
    assert rest[1000] == pytest.approx(0.5, abs=0.01)
    assert abs(rest[2500]) < 0.01  # the stinger ended with its chapter


def test_a_stinger_is_ducked_under_a_line_and_full_in_the_pause(tmp_path):
    mix = _mix(bed_db=-120.0, stinger_db=0.0, stinger_fade_s=0.0001, duck_db=-20.0)
    write_wav(tmp_path / "bed.wav", np.full(300, 0.1), RATE)
    write_wav(tmp_path / "sting.wav", np.full(8 * RATE, 0.5), RATE)
    write_wav(tmp_path / "say.wav", np.full(RATE, 0.3), RATE)
    plan = _plan([Chapter(0.0, "Opening")], 8)
    plan = EpisodePlan(plan.segments, plan.chapters, 30, (Cue(2.0, "Hi.", 1.0),))
    paths = mix_stems(
        plan, {"Hi.": tmp_path / "say.wav"}, {}, [tmp_path / "bed.wav"], mix, tmp_path,
        {"Opening": tmp_path / "sting.wav"},
    )  # fmt: skip
    rest = read_wav(paths[1], RATE)
    assert rest[round(0.5 * RATE)] == pytest.approx(0.5, abs=0.01)  # a pause: full level
    assert rest[round(2.5 * RATE)] == pytest.approx(0.05, abs=0.01)  # under the line: -20 dB


# --- human delivery (run 11 slice c) ----------------------------------------------------------

from kdp_longform.domain.narration import Cue, gap_factor  # noqa: E402
from kdp_longform.infrastructure.audio_mixer import breath_placements  # noqa: E402


def test_gap_factor_is_repeatable_bounded_and_varies():
    factors = [gap_factor(f"Line number {number}.") for number in range(200)]
    assert factors == [gap_factor(f"Line number {number}.") for number in range(200)]
    assert all(-1.0 <= value <= 1.0 for value in factors)
    assert max(factors) - min(factors) > 1.5  # the gaps really do differ


def _mix(**changes):
    mix = load_audio_settings(ROOT / "config" / "audio.toml").mix
    return type(mix)(**{**mix.__dict__, "sample_rate": RATE, **changes})


def test_a_long_line_gets_a_breath_with_room_for_it_and_files_rotate():
    mix = _mix(breath_min_line_s=2.0, breath_gap_s=0.1)
    breaths = [np.full(500, 0.1, dtype=np.float32), np.full(300, 0.2, dtype=np.float32)]
    cues = (
        Cue(1.0, "short", 0.5),  # too short for a breath
        Cue(3.0, "long one", 2.5),
        Cue(5.6, "long two", 2.5),  # starts 0.1 s after the last ends: no room for a breath
        Cue(10.0, "long three", 3.0),
    )
    plan = EpisodePlan((), (), 30, cues)
    placed = breath_placements(plan, breaths, mix)
    assert [round(start, 2) for start, _ in placed] == [2.4, 9.6]
    assert [clip.size for _, clip in placed] == [500, 300]  # in turn
    assert breath_placements(plan, [], mix) == []


def test_room_tone_sits_under_the_whole_video_and_ignores_the_duck(tmp_path):
    mix = _mix(room_db=0.0, bed_db=-120.0, duck_db=-60.0)
    write_wav(tmp_path / "bed.wav", np.full(300, 0.1), RATE)
    write_wav(tmp_path / "room.wav", np.full(400, 0.2), RATE)
    write_wav(tmp_path / "say.wav", np.full(500, 0.3), RATE)
    plan = _plan([Chapter(0.0, "Opening")], 4)
    plan = EpisodePlan(plan.segments, plan.chapters, 30, (Cue(1.0, "Hi.", 0.5),))
    paths = mix_stems(
        plan,
        {"Hi.": tmp_path / "say.wav"},
        {},
        [tmp_path / "bed.wav"],
        mix,
        tmp_path,
        None,
        (),
        tmp_path / "room.wav",
    )
    rest = read_wav(paths[1], RATE)
    assert rest[500] == pytest.approx(0.2, abs=0.01)
    assert rest[1200] == pytest.approx(0.2, abs=0.01)  # under speech, still there


def test_a_breath_is_cut_to_its_burst_softened_and_dulled():
    from kdp_longform.infrastructure.audio_mixer import shaped_breath

    mix = _mix(breath_trim_db=20.0, breath_pad_s=0.0, breath_fade_s=0.1, breath_lowpass_hz=0.0)
    rng = np.random.default_rng(1)
    raw = (rng.standard_normal(3 * RATE) * 0.01).astype(np.float32)  # room hiss
    raw[RATE : RATE + RATE // 2] += (rng.standard_normal(RATE // 2) * 0.5).astype(np.float32)
    out = shaped_breath(raw, mix)
    assert 0.4 * RATE <= out.size <= 0.6 * RATE  # the hiss around the burst is gone
    assert abs(out[0]) < 0.05 and abs(out[-1]) < 0.05  # faded at both ends
    bright = np.sin(2 * np.pi * (RATE * 0.4) * np.arange(RATE) / RATE).astype(np.float32)
    dull = shaped_breath(bright, _mix(breath_lowpass_hz=RATE * 0.1, breath_fade_s=0.0))
    assert np.abs(dull).max() < 0.05 * np.abs(bright).max()  # highs above the cutoff are cut


def test_a_line_ending_pauses_by_its_punctuation():
    from kdp_longform.domain.narration import punctuation_pause_s

    pauses = (0.35, 0.15, 0.5)
    assert punctuation_pause_s("Who did it?", pauses) == 0.35
    assert punctuation_pause_s('He said "who?"', pauses) == 0.35  # a closing quote is skipped
    assert punctuation_pause_s("You found it!", pauses) == 0.15
    assert punctuation_pause_s("Well...", pauses) == punctuation_pause_s("Well…", pauses) == 0.5
    assert punctuation_pause_s("A plain statement.", pauses) == 0.0


def test_a_spoken_breath_needs_no_file_and_sits_at_its_own_level():
    from kdp_longform.infrastructure.audio_pipeline import sound_files

    settings = load_audio_settings(ROOT / "config" / "audio.toml")
    spoken = type(settings)(
        **{**settings.__dict__, "mix": replace(settings.mix, breath_source="voice")}
    )
    assert sound_files(spoken, ROOT.parent / "assets" / "audio").breaths == ()
    assert spoken.mix.breath_level_db == spoken.mix.breath_voice_db
    assert settings.mix.breath_level_db == settings.mix.breath_db


def test_a_silent_tail_is_cut_so_a_looped_bed_has_no_hole():
    tone = np.full(RATE, 0.5, dtype=np.float32)
    samples = np.concatenate([tone, np.zeros(RATE * 4, dtype=np.float32)])
    result = prepared(samples, RATE, "bed", TUNING)
    assert np.abs(result[-1]) > 0.01
