"""Narration (Q5 plan): spec lines, cue plan and stretch, duck schedule, cache key, gates."""

import dataclasses
import json
import shutil
import wave
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.adapters.ffmpeg_commands import (
    ebur128_args,
    master_args,
    master_graph,
    measure_args,
    mux_args,
    parse_ebur128,
    voice_chain,
)
from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode, spoken_texts
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.chapters import check_chapters
from kdp_longform.application.speech import estimated_speech_s, speech_cache_key
from kdp_longform.domain.duck import duck_breakpoints, merge_windows
from kdp_longform.domain.episode_plan import EpisodePlan
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.narration import FOLEY_SOUNDS, Cue, SoundEvent
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.audio_mixer import mix_stems
from kdp_longform.infrastructure.config import (
    ConfigError,
    load_audio_settings,
    load_case_episode,
    load_case_profile,
)
from kdp_longform.infrastructure.episode_runner import episode_folders
from kdp_longform.infrastructure.kokoro_synth import KokoroSpeechSynth, checked_model_files
from kdp_longform.infrastructure.licensed_files import AssetLicenceError, LicensedFolder
from kdp_longform.infrastructure.sound_maker import COLD_OPEN_SOUNDS, FOLEY, make_sounds
from kdp_longform.infrastructure.wav_files import AudioFileError, read_wav, write_wav
from kdp_longform.main import main

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
AUDIO = ROOT / "config" / "audio.toml"
PACK = PACKS / "story_v2.video_pack.json"
TIMING = NarrationSettings(lead_s=0.5, gap_s=0.5, tail_s=1.0, nudge_at=0.5)
ONE_WORD_S = 0.5  # the fake synth says each word in half a second


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def profile():
    return load_case_profile(PROFILE), replace(
        load_case_episode(PROFILE),
        spotlights_per_puzzle=0,
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )


def _words_s(text: str) -> float:
    return len(text.split()) * ONE_WORD_S


VOICE = Voiceover(TIMING, _words_s)


@pytest.fixture(scope="module")
def document(case_book, profile, settings):
    """A narrated spec for mystery 1: every line key filled with distinct dummy text."""
    draft = draft_case_episode(
        case_book,
        1,
        *profile,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="cozy_mystery",
    )
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook line.")
    for key in data["lines"]:
        data["lines"][key] = f"Dummy {key} line."
    for choice in data["rounds"]:
        for key in choice["lines"]:
            choice["lines"][key] = f"Dummy {key} line for puzzle {choice['puzzle']}."
    return data


def _spec(case_book, data):
    return parse_case_spec(json.dumps(data), case_book)


def _set(data, path, value):
    data = json.loads(json.dumps(data))
    target = data
    for key in path[:-1]:
        target = target[key]
    target[path[-1]] = value
    return data


# --- spec lines -------------------------------------------------------------------------------


def test_the_drafter_writes_every_line_key_as_a_distinct_placeholder(document, case_book):
    spec = _spec(case_book, document)
    keys = {
        "cold_open", "intro", "proof", "plan", "board", "hint_1", "hint_2", "solution", "ranks",
    }  # fmt: skip
    assert set(spec.lines) == keys
    assert all(set(choice.lines) == {"intro", "nudge", "reveal"} for choice in spec.rounds)


@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        (["lines", "board"], "x" * 201, "at most 200"),
        (["lines", "board"], "", "empty"),
        (["lines", "board"], 3, "expected a string"),
        (["lines", "hint_3"], "Hi.", "unknown key"),
        (["rounds", 0, "lines", "nudge"], "TODO: nudge", "placeholder"),
        (["rounds", 0, "lines", "outro"], "Bye.", "unknown key"),
        (["rounds", 1, "lines", "intro"], "dummy  INTRO line for puzzle 1.", "used twice"),
        (["lines", "intro"], "Dummy hook line.", "used twice"),
    ],
)
def test_bad_narration_line_is_refused(case_book, document, path, value, expected):
    with pytest.raises(PackError, match=expected):
        _spec(case_book, _set(document, path, value))


def test_every_line_key_is_optional(case_book, document):
    data = _set(document, ["lines"], {"outro": "Bye."})
    data = _set(data, ["rounds", 0, "lines"], {"nudge": "Only a nudge."})
    spec = _spec(case_book, data)
    assert spec.lines == {} and spec.rounds[0].lines == {"nudge": "Only a nudge."}


def test_a_made_for_kids_episode_has_no_comment_prompt(case_book, document):
    kids = _set(document, ["audience"], "made_for_kids")
    _spec(case_book, kids)
    asking = _set(kids, ["rounds", 2, "lines", "reveal"], "Leave a Comment with your score!")
    with pytest.raises(PackError, match="no comment prompt"):
        _spec(case_book, asking)
    _spec(case_book, _set(asking, ["audience"], "general"))


# --- cue plan and stretch ---------------------------------------------------------------------


def _segment_starts(plan: EpisodePlan) -> list[tuple[float, object]]:
    starts, frames = [], 0
    for segment in plan.segments:
        if segment.start_frame == 0:
            starts.append((frames / plan.fps, segment.round_plan))
        frames += segment.frames
    return starts


def test_the_narrator_says_the_lines_and_the_pack_text_in_video_order(
    case_book, document, profile, settings
):
    spec = _spec(case_book, document)
    plan = plan_case_episode(spec, case_book, *profile, settings, VOICE)
    mystery, _ = find_mystery(case_book, 1)
    texts = [cue.text for cue in plan.cues]
    assert texts == spoken_texts(spec, case_book, *profile, settings, TIMING)
    assert texts[:5] == [
        "Dummy cold_open line.",
        "Dummy intro line.",
        "Dummy proof line.",
        "Dummy plan line.",
        mystery.opening,
    ]
    assert "Dummy hook line." not in texts  # a headline on screen only (ADR 0021)
    first_round = texts[5:9]
    assert first_round == [
        "Dummy intro line for puzzle 1.",
        "Dummy nudge line for puzzle 1.",
        "Dummy reveal line for puzzle 1.",
        mystery.beats[0],
    ]
    # The pack's story text is said unchanged, and the solution comes last before the outro.
    assert texts[-4:] == [
        "Dummy solution line.",
        mystery.hints[-1],
        mystery.reveal,
        "Dummy outro line.",
    ]
    starts = [cue.start_s for cue in plan.cues]
    assert starts == sorted(starts)
    assert all(a.end_s <= b.start_s for a, b in zip(plan.cues, plan.cues[1:], strict=False))
    assert plan.cues[-1].end_s + TIMING.tail_s <= plan.duration_s + 1 / plan.fps


def test_lines_sit_where_the_plan_says(case_book, document, profile, settings):
    plan = plan_case_episode(_spec(case_book, document), case_book, *profile, settings, VOICE)
    by_text = {cue.text: cue for cue in plan.cues}
    starts = _segment_starts(plan)
    cold_start, _ = starts[0]
    assert by_text["Dummy cold_open line."].start_s == pytest.approx(cold_start + TIMING.lead_s)
    opening_start, _ = starts[1]
    assert by_text["Dummy intro line."].start_s == pytest.approx(opening_start + TIMING.lead_s)
    proof = by_text["Dummy proof line."]
    intro = by_text["Dummy intro line."]
    assert proof.start_s == pytest.approx(intro.end_s + TIMING.gap_s)
    round_start, round_plan = next(item for item in starts if hasattr(item[1], "solve_s"))
    nudge = by_text["Dummy nudge line for puzzle 1."]
    expected = round_start + round_plan.establish_s + round_plan.solve_s * TIMING.nudge_at
    assert nudge.start_s == pytest.approx(expected)
    reveal = by_text["Dummy reveal line for puzzle 1."]
    assert reveal.start_s == pytest.approx(round_start + round_plan.missing_start_s + TIMING.lead_s)
    note = by_text[round_plan.note]
    assert note.start_s == pytest.approx(round_start + round_plan.note_start_s + TIMING.lead_s)


def test_screens_stretch_to_fit_their_lines_and_the_solve_window_never_does(
    case_book, document, profile, settings
):
    spec = _spec(case_book, document)
    silent = plan_case_episode(spec, case_book, *profile, settings)
    slow = Voiceover(TIMING, lambda text: _words_s(text) * 3)
    plan = plan_case_episode(spec, case_book, *profile, settings, slow)
    assert silent.cues == ()
    assert plan.duration_s > silent.duration_s
    quiet, spoken = _segment_starts(silent), _segment_starts(plan)
    for (_, before), (_, after) in zip(quiet, spoken, strict=True):
        if hasattr(before, "solve_s"):
            assert after.solve_s == before.solve_s
            assert after.establish_s == before.establish_s
            assert after.note_s >= before.note_s and after.missing_s >= before.missing_s
        else:
            assert after.duration_s >= before.duration_s
    opening_start, opening = spoken[0]
    said = [cue for cue in plan.cues if cue.start_s < opening_start + opening.duration_s]
    assert opening.duration_s == pytest.approx(said[-1].end_s + TIMING.tail_s - opening_start)
    check_chapters(plan.chapters, plan.duration_s, settings.chapters)


def test_gap_jitter_varies_the_gaps_within_its_share(case_book, document, profile, settings):
    spec = _spec(case_book, document)
    jittered = replace(TIMING, gap_jitter=0.4)
    plain = plan_case_episode(spec, case_book, *profile, settings, VOICE)
    varied = plan_case_episode(spec, case_book, *profile, settings, Voiceover(jittered, _words_s))

    def gaps(plan):
        return [
            round(after.start_s - before.end_s, 6)
            for before, after in zip(plan.cues, plan.cues[1:], strict=False)
            if after.start_s - before.end_s < 1.0
        ]

    assert len(set(gaps(varied))) > len(set(gaps(plain)))
    assert all(
        TIMING.gap_s * 0.6 - 1e-6 <= gap <= TIMING.gap_s * 1.4 + 1e-6
        for gap in gaps(varied)
        if abs(gap - TIMING.gap_s) < 0.3
    )
    assert (
        varied.cues
        == plan_case_episode(
            spec, case_book, *profile, settings, Voiceover(jittered, _words_s)
        ).cues
    )  # the same input gives the same plan


@pytest.mark.parametrize(
    ("key", "message"),
    [("nudge", "the nudge line does not fit"), ("intro", "the intro line is too long")],
)
def test_a_line_too_long_for_the_solve_window_names_itself(
    case_book, document, profile, settings, key, message
):
    slow_line = "This line takes a full minute to say."
    data = _set(document, ["rounds", 1, "lines", key], slow_line)
    minute = Voiceover(TIMING, lambda text: 60.0 if text == slow_line else _words_s(text))
    with pytest.raises(PlanError, match=f"puzzle 2: {message}"):
        plan_case_episode(_spec(case_book, data), case_book, *profile, settings, minute)


def test_foley_marks_the_clock_the_found_words_the_clue_and_the_screens(
    case_book, document, profile, settings
):
    plan = plan_case_episode(_spec(case_book, document), case_book, *profile, settings, VOICE)
    round_start, first = next(item for item in _segment_starts(plan) if hasattr(item[1], "solve_s"))
    in_round = [
        event
        for event in plan.sounds
        if round_start <= event.start_s < round_start + first.duration_s
    ]
    kinds = [event.sound for event in in_round]
    low = int(settings.timer.low_time_s)
    assert kinds == ["clock"] * low + ["tick"] * len(first.targets) + ["chime"]
    assert in_round[low].start_s == pytest.approx(round_start + first.reveal_start_s)
    assert in_round[low - 1].start_s == pytest.approx(round_start + first.reveal_start_s - 1)
    assert in_round[-1].start_s == pytest.approx(round_start + first.clue_start_s)
    pages = [event for event in plan.sounds if event.sound == "page"]
    rounds = len(document["rounds"])
    # Cold open, roadmap, first board, a board after each puzzle, case board, two hints, outro.
    assert len(pages) == 1 + 1 + 1 + rounds + 1 + 2 + 1
    starts = [event.start_s for event in plan.sounds]
    assert starts == sorted(starts)


def test_the_estimate_counts_words():
    assert estimated_speech_s("one two three", 180) == pytest.approx(1.0)
    assert estimated_speech_s("", 180) == 0.0


# --- duck schedule ----------------------------------------------------------------------------


def test_close_windows_merge_and_far_ones_stay_apart():
    assert merge_windows([(5, 6), (1, 2), (2.5, 3)], attack_s=0.4, release_s=0.8) == [
        (1, 3),
        (5, 6),
    ]
    assert merge_windows([(1, 2), (3.3, 4)], attack_s=0.4, release_s=0.8) == [(1, 2), (3.3, 4)]
    assert merge_windows([(1, 4), (2, 3)], attack_s=0.4, release_s=0.8) == [(1, 4)]
    assert merge_windows([(2, 2), (3, 1)], attack_s=0.4, release_s=0.8) == []


def test_breakpoints_ramp_down_before_speech_and_up_after():
    points = duck_breakpoints([(2.0, 3.0), (10.0, 11.0)], 20.0, -10.0, 0.4, 0.8)
    assert points == [
        (0.0, 0.0),
        (1.6, 0.0),
        (2.0, -10.0),
        (3.0, -10.0),
        (3.8, 0.0),
        (9.6, 0.0),
        (10.0, -10.0),
        (11.0, -10.0),
        (11.8, 0.0),
        (20.0, 0.0),
    ]


def test_ramps_are_cut_at_the_edges_of_the_episode():
    starts_ducked = duck_breakpoints([(0.0, 1.0)], 5.0, -10.0, 0.4, 0.8)
    assert starts_ducked[:2] == [(0.0, -10.0), (0.0, -10.0)]
    half_ramp = duck_breakpoints([(0.2, 1.0)], 5.0, -10.0, 0.4, 0.8)
    assert half_ramp[0] == (0.0, pytest.approx(-5.0))
    cut = duck_breakpoints([(4.0, 4.6)], 5.0, -10.0, 0.4, 0.8)
    assert cut[-2:] == [(4.6, -10.0), (5.0, pytest.approx(-5.0))]
    assert duck_breakpoints([], 5.0, -10.0, 0.4, 0.8) == [(0.0, 0.0), (5.0, 0.0)]


# --- cache key, model and licence gates -------------------------------------------------------


def test_the_cache_key_changes_with_anything_that_changes_the_sound():
    voice = load_audio_settings(AUDIO).voice
    base = speech_cache_key("Hello.", voice, "kokoro-onnx 0.6.1")
    assert base == speech_cache_key("Hello.", voice, "kokoro-onnx 0.6.1")
    changed = [
        speech_cache_key("Hello!", voice, "kokoro-onnx 0.6.1"),
        speech_cache_key("Hello.", voice, "kokoro-onnx 0.6.2"),
        *(
            speech_cache_key("Hello.", replace(voice, **{field: value}), "kokoro-onnx 0.6.1")
            for field, value in (
                ("voice", "af_bella"),
                ("speed", 1.1),
                ("lang", "en-gb"),
                ("model_sha256", "0" * 64),
                ("voices_sha256", "1" * 64),
            )
        ),
    ]
    assert len({base, *changed}) == len(changed) + 1


def _licences(folder: Path, *names: str, commercial: bool = True) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    entries = [
        f'[[file]]\npath = "{name}"\nlicence = "test"\nsource = "test"\n'
        f'commercial_use = {"true" if commercial else "false"}\naccessed = "2026-12-05"\n'
        for name in names
    ]
    (folder / "LICENCES.toml").write_text("\n".join(entries), encoding="utf-8")


def test_the_licence_gate_refuses_unlisted_missing_and_non_commercial_files(tmp_path):
    _licences(tmp_path, "listed.wav")
    (tmp_path / "listed.wav").write_bytes(b"x")
    (tmp_path / "unlisted.wav").write_bytes(b"x")
    gate = LicensedFolder(tmp_path)
    assert gate.path("listed.wav") == tmp_path / "listed.wav"
    with pytest.raises(AssetLicenceError, match="no entry"):
        gate.path("unlisted.wav")
    _licences(tmp_path, "listed.wav", "gone.wav")
    with pytest.raises(AssetLicenceError, match="missing"):
        LicensedFolder(tmp_path).path("gone.wav")
    _licences(tmp_path, "listed.wav", commercial=False)
    with pytest.raises(AssetLicenceError, match="commercial"):
        LicensedFolder(tmp_path)
    (tmp_path / "LICENCES.toml").write_text('[[file]]\npath = "a.wav"\n', encoding="utf-8")
    with pytest.raises(AssetLicenceError, match="lacks"):
        LicensedFolder(tmp_path)
    with pytest.raises(AssetLicenceError, match="cannot read"):
        LicensedFolder(tmp_path / "nowhere")


def test_the_model_must_be_listed_and_match_its_pinned_hash(tmp_path):
    voice = load_audio_settings(AUDIO).voice
    _licences(tmp_path, voice.model_file, voice.voices_file)
    (tmp_path / voice.model_file).write_bytes(b"model")
    (tmp_path / voice.voices_file).write_bytes(b"voices")
    with pytest.raises(AssetLicenceError, match="does not match the SHA-256"):
        checked_model_files(tmp_path, voice)
    pinned = replace(
        voice,
        model_sha256="2fa0f8b7d6b3cfa1b0b1d3ec2b4c0c9e4f3a1f4f6c0b6d5c3a5b1b6b1d2e7c0e",
    )
    (tmp_path / voice.model_file).unlink()
    with pytest.raises(AssetLicenceError, match="missing"):
        checked_model_files(tmp_path, pinned)
    _licences(tmp_path, voice.voices_file)
    with pytest.raises(AssetLicenceError, match="no entry"):
        checked_model_files(tmp_path, voice)


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('voice = "af_heart"', 'voice = "af_heart"\nextra = 1', "unknown"),
        ('model_file = "kokoro-v1.0.onnx"', 'model_file = "../kokoro.onnx"', "plain names"),
        ('bed_files = ["silent_partner_calm.wav"', 'bed_files = ["a/b.wav"', "plain names"),
        (
            'bed_files = ["silent_partner_calm.wav", "calm_ambient_music.wav"]',
            "bed_files = []",
            "bed_files",
        ),
        ("foley_max_s = { tick = 0.4, ", "foley_max_s = { ", "foley_max_s"),
        ("bed_rms = 0.2", "bed_rms = 1.5", "bed_rms"),
        ("nudge_at = 0.5", "nudge_at = 1.5", "nudge_at"),
        ("duck_db = -10.0", "duck_db = 3.0", "0 or below"),
        ("integrated_lufs = -14.0", "integrated_lufs = -2.0", "integrated_lufs"),
        ('bitrate = "384k"', 'bitrate = "384"', "bitrate"),
        ("foley_db = { tick = -16.0, ", "foley_db = { ", "foley_db"),
        ("speed = 1.0", "speed = 0", "above 0"),
    ],
)
def test_bad_audio_config_is_refused(tmp_path, old, new, expected):
    text = AUDIO.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "audio.toml"
    path.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(ConfigError, match=expected):
        load_audio_settings(path)


# --- mixer and sounds -------------------------------------------------------------------------


def test_the_mixer_places_clips_and_ducks_the_bed(tmp_path):
    rate = 1000
    mix = replace(
        load_audio_settings(AUDIO).mix,
        sample_rate=rate,
        voice_db=0.0,
        bed_db=0.0,
        duck_db=-20.0,
        attack_s=0.1,
        release_s=0.1,
        bed_crossfade_s=0.05,
        foley_db=dict.fromkeys(("tick", "chime", "page", "clock"), 0.0),
        foley_start_s=dict.fromkeys(("tick", "chime", "page", "clock"), 0.0),
        foley_max_s=dict.fromkeys(("tick", "chime", "page", "clock"), 1.0),
        foley_fade_s=0.0001,
    )
    write_wav(tmp_path / "bed.wav", np.full(300, 0.1), rate)
    write_wav(tmp_path / "say.wav", np.full(500, 0.5), rate)
    write_wav(tmp_path / "tick.wav", np.full(10, 0.25), rate)
    plan = EpisodePlan((), (), 30, (Cue(1.0, "Hi.", 0.5),), (SoundEvent(3.0, "tick"),))
    foley = dict.fromkeys(("tick", "chime", "page", "clock"), tmp_path / "tick.wav")
    plan = _with_duration(plan, 4.0)  # one plain segment gives the plan its length
    paths = mix_stems(
        plan, {"Hi.": tmp_path / "say.wav"}, foley, [tmp_path / "bed.wav"], mix, tmp_path
    )
    voice, rest, bed = (read_wav(path, rate) for path in paths)
    assert voice.size == rest.size == bed.size == 4 * rate
    assert bed[500] == pytest.approx(0.1, abs=0.001)  # far from speech: full bed
    assert bed[1200] == pytest.approx(0.01, abs=0.001)  # under speech: -20 dB
    assert voice[1200] == pytest.approx(0.5, abs=0.001) and voice[999] == 0.0
    assert voice[1500] == 0.0  # the clip ended
    assert rest[3005] == pytest.approx(0.35, abs=0.002)  # tick over the full bed
    with pytest.raises(AudioFileError, match="Hz"):
        read_wav(paths[0], 48000)
    write_wav(tmp_path / "say.wav", np.full(500, 0.999), rate)
    with pytest.raises(AudioFileError, match="voice.wav would clip"):
        mix_stems(plan, {"Hi.": tmp_path / "say.wav"}, foley, [tmp_path / "bed.wav"], mix, tmp_path)


def _with_duration(plan: EpisodePlan, seconds: float) -> EpisodePlan:
    from kdp_longform.domain.episode_plan import SegmentSpec

    segment = SegmentSpec(0, "case_screen", round(seconds * plan.fps), "test")
    return dataclasses.replace(plan, segments=(segment,))


def test_make_sounds_writes_listed_files_and_respects_other_licence_records(tmp_path):
    assert set(FOLEY) == set(FOLEY_SOUNDS)  # every sound a plan can ask for gets a file
    mix = load_audio_settings(AUDIO).mix
    written = make_sounds(tmp_path, mix)
    # the foley, the bed and the cold open sounds (ADR 0023)
    assert len(written) == len(FOLEY) + 1 + len(COLD_OPEN_SOUNDS)
    for folder in ("foley", "beds", "cold_open"):
        gate = LicensedFolder(tmp_path / folder)
        for path in written:
            if path.parent.name == folder:
                assert gate.path(path.name) == path
                with wave.open(str(path), "rb") as handle:
                    assert handle.getframerate() == mix.sample_rate
    first = (tmp_path / "foley" / "chime.wav").read_bytes()
    make_sounds(tmp_path, mix)
    assert (tmp_path / "foley" / "chime.wav").read_bytes() == first  # the same seed, the same file
    (tmp_path / "beds" / "LICENCES.toml").write_text("# owner's own record\n", encoding="utf-8")
    with pytest.raises(FileExistsError, match="not touching"):
        make_sounds(tmp_path, mix)


MODEL = ROOT / "input" / "models" / "kokoro"


@pytest.mark.skipif(not (MODEL / "kokoro-v1.0.onnx").is_file(), reason="model not downloaded")
def test_kokoro_speaks_a_line_once_and_then_reads_the_cache(tmp_path):
    synth = KokoroSpeechSynth(MODEL, tmp_path, load_audio_settings(AUDIO).voice)
    clip = synth.clip("Good evening, detective.")
    again = synth.clip("Good evening, detective.")
    assert again == clip and synth.new_clips == 1
    assert 0.5 < clip.duration_s < 5.0


# --- ffmpeg audio commands (golden) -----------------------------------------------------------

EBUR128_TAIL = """[Parsed_ebur128_0 @ 0000] t: 443.6 TARGET:-23 LUFS M: -40.1 S: -38.2 I: -14.2 LUFS
[Parsed_ebur128_0 @ 0000] Summary:

  Integrated loudness:
    I:         -14.2 LUFS
    Threshold: -30.6 LUFS

  True peak:
    Peak:       -4.7 dBFS
[out#0/null @ 0000] video:0KiB audio:83188KiB
size=N/A time=00:07:23.66 bitrate=N/A speed= 147x
"""


def test_the_master_graph_and_commands_are_golden():
    audio = load_audio_settings(AUDIO)
    loudness, output = audio.loudness, audio.output
    chain = voice_chain(loudness, -25.5, 6.7)
    assert chain == (
        "acompressor=threshold=0.074989:ratio=6.0:attack=0.2:release=150.0"
        ":knee=2:detection=peak,volume=6.70dB"
    )
    graph = master_graph(loudness, output, chain, 15.1)
    assert graph == (
        f"[0:a]{chain}[voice];[voice][1:a]amix=inputs=2:normalize=0,volume=15.10dB"
        ",aresample=96000,alimiter=limit=0.785236:attack=1:release=60:level=disabled"
        ",aresample=48000"
    )
    assert "alimiter" not in master_graph(loudness, output, "anull", 0.0, limit=False)
    # Windows paths with spaces stay single arguments: no shell is involved.
    voice, rest = Path(r"C:\My Work\voice.wav"), Path(r"C:\My Work\rest.wav")
    assert measure_args([voice], "anull") == [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(voice),
        "-af", "anull,ebur128=peak=true", "-f", "null", "-",
    ]  # fmt: skip
    assert measure_args([voice, rest], graph)[5:8] == ["-i", str(rest), "-filter_complex"]
    master = Path(r"C:\My Work\master.wav")
    assert master_args(voice, rest, graph, output, master) == [
        "ffmpeg", "-y", "-hide_banner", "-nostats", "-i", str(voice), "-i", str(rest),
        "-filter_complex", f"{graph},ebur128=peak=true",
        "-ac", "2", "-c:a", "pcm_s16le", str(master),
    ]  # fmt: skip
    video, out = Path(r"C:\My Work\silent.mp4"), Path(r"C:\My Work\video.mp4")
    assert mux_args(video, master, output, out) == [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-i", str(video), "-i", str(master),
        "-map", "0:v:0", "-map", "1:a:0", "-c:v", "copy",
        "-c:a", "aac", "-aac_coder", "fast", "-b:a", "384k", "-ar", "48000",
        "-movflags", "+faststart", str(out),
    ]  # fmt: skip
    assert ebur128_args(out) == [
        "ffmpeg", "-hide_banner", "-nostats", "-i", str(out),
        "-map", "0:a:0", "-af", "ebur128=peak=true", "-f", "null", "-",
    ]  # fmt: skip


def test_the_ebur128_summary_is_read_and_trimmed():
    summary, integrated, peak = parse_ebur128(EBUR128_TAIL)
    assert (integrated, peak) == (-14.2, -4.7)
    assert summary.startswith("Summary:") and summary.endswith("Peak:       -4.7 dBFS\n")
    assert "out#0" not in summary and "size=" not in summary
    silent = EBUR128_TAIL.replace("-4.7 dBFS", "-inf dBFS")
    assert parse_ebur128(silent)[2] == float("-inf")
    with pytest.raises(ValueError, match="no summary"):
        parse_ebur128("nothing here")
    with pytest.raises(ValueError, match="lacks"):
        parse_ebur128("Summary:\n  I: abc LUFS\n")


# --- spoken sound words -----------------------------------------------------------------------

WORDS = {"page": "Whoosh!", "chime": "Boom!", "tick": "Pow!", "clock": "Tick!"}


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ({"gong": "Bong!"}, "unknown key"),
        ({"page": ""}, "empty"),
        ({"page": 3}, "expected a string"),
        ({"page": "x" * 21}, "at most 20"),
        ({"page": "TODO: word"}, "placeholder"),
        (["Whoosh!"], "expected an object"),
    ],
)
def test_bad_sound_word_is_refused(case_book, document, value, expected):
    with pytest.raises(PackError, match=expected):
        _spec(case_book, {**document, "sound_words": value})


def test_sound_words_are_spoken_in_place_of_their_effects(case_book, document, profile, settings):
    plain = plan_case_episode(_spec(case_book, document), case_book, *profile, settings, VOICE)
    spec = _spec(case_book, {**document, "sound_words": WORDS})
    plan = plan_case_episode(spec, case_book, *profile, settings, VOICE)
    said = [cue for cue in plan.cues if cue.text in WORDS.values()]
    assert plan.sounds == ()
    assert len(said) == len(plain.sounds)
    assert [cue.start_s for cue in plan.cues] == sorted(cue.start_s for cue in plan.cues)
    # The opening board turns the page: its word ends before the next line starts.
    first = plan.cues.index(said[0])
    assert said[0].end_s <= plan.cues[first + 1].start_s
    texts = spoken_texts(spec, case_book, *profile, settings, TIMING)
    assert set(WORDS.values()) <= set(texts)


def test_a_sound_without_a_word_keeps_its_effect(case_book, document, profile, settings):
    spec = _spec(case_book, {**document, "sound_words": {"page": "Whoosh!"}})
    plan = plan_case_episode(spec, case_book, *profile, settings, VOICE)
    assert {event.sound for event in plan.sounds} == {"chime", "tick", "clock"}


def test_a_sound_word_never_talks_over_the_narrator(case_book, document, profile, settings):
    long_nudge = " ".join(["go"] * 56)  # 28 s at the fake rate, into the countdown
    data = _set(document, ["rounds", 0, "lines", "nudge"], long_nudge)
    spec = _spec(case_book, {**data, "sound_words": WORDS})
    plan = plan_case_episode(spec, case_book, *profile, settings, VOICE)
    nudge = next(cue for cue in plan.cues if cue.text == long_nudge)
    inside = [cue for cue in plan.cues if nudge.start_s < cue.start_s < nudge.end_s]
    assert inside == []
    assert any(nudge.start_s < event.start_s < nudge.end_s for event in plan.sounds)


# --- a draft that stops after one puzzle (--until-puzzle) ---------------------------------------


def test_a_plan_until_a_puzzle_is_the_start_of_the_full_plan_without_the_ending(
    case_book, document, profile, settings
):
    spec = _spec(case_book, document)
    full = plan_case_episode(spec, case_book, *profile, settings, VOICE)
    short = plan_case_episode(spec, case_book, *profile, settings, VOICE, until_puzzle=1)
    titles = [chapter.title for chapter in short.chapters]
    assert titles[-1] == "Puzzle 1"
    assert "Solution" not in titles and "Puzzle 2" not in titles
    assert short.segments == full.segments[: len(short.segments)]
    assert 0 < len(short.cues) < len(full.cues)
    assert short.cues == full.cues[: len(short.cues)]
    assert short.duration_s < full.duration_s
    # The last puzzle gives the whole video, so the cut changes nothing there except the rules.
    last = plan_case_episode(spec, case_book, *profile, settings, VOICE, until_puzzle=3)
    assert [c.title for c in last.chapters][-1] == "Puzzle 3"


def test_only_the_lines_up_to_the_puzzle_are_voiced(case_book, document, profile, settings):
    spec = _spec(case_book, document)
    everything = spoken_texts(spec, case_book, *profile, settings, TIMING)
    short = spoken_texts(spec, case_book, *profile, settings, TIMING, until_puzzle=1)
    assert 0 < len(short) < len(everything)
    assert set(short) <= set(everything)
    assert spec.outro_line in everything and spec.outro_line not in short
    assert spec.rounds[1].lines["intro"] not in short


@pytest.mark.parametrize("puzzle", [0, 4, -1])
def test_an_unknown_puzzle_number_is_refused(case_book, document, profile, settings, puzzle):
    spec = _spec(case_book, document)
    with pytest.raises(PlanError, match="puzzles 1 to 3"):
        plan_case_episode(spec, case_book, *profile, settings, VOICE, until_puzzle=puzzle)


def test_generate_until_a_puzzle_is_only_a_draft_of_a_case_file_video(tmp_path, capsys):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    book = tmp_path / "input" / "books" / "synthetic-case"
    book.mkdir(parents=True)
    shutil.copy(PACK, book / "video_pack.json")
    spec = tmp_path / "spec.json"
    spec.write_text('{"mode": "case_file", "book_slug": "synthetic-case"}', encoding="utf-8")
    command = ["--root", str(tmp_path), "generate", str(spec), "--until-puzzle", "1"]
    assert main(command) == 1
    assert "add --draft" in capsys.readouterr().err
    spec.write_text('{"mode": "quiz", "book_slug": "synthetic-case"}', encoding="utf-8")
    assert main([*command, "--draft"]) == 1
    assert "only a case file video" in capsys.readouterr().err


def test_a_partial_draft_has_its_own_output_and_work_folders():
    root = Path("root")
    full = episode_folders(root, "book", "case-002", True)
    final = episode_folders(root, "book", "case-002", False)
    short = episode_folders(root, "book", "case-002", True, "draft-until-1")
    assert full == (root / "output/book/case-002/draft", root / "work/book/case-002")
    assert final[0] == root / "output/book/case-002"
    assert short == (
        root / "output/book/case-002/draft-until-1",
        root / "work/book/case-002-draft-until-1",
    )
    assert short[1] != full[1] and short[0] != full[0]
