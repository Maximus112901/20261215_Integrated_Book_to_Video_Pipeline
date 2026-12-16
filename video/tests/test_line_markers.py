"""Per-line speed and pause markers (docs/plans/spotlight-case-format.md, part A item 14)."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.application.captions import srt_text
from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.episode_outputs import script_text
from kdp_longform.application.speech import estimated_speech_s, speech_cache_key
from kdp_longform.domain.delivery_markers import marked_line
from kdp_longform.domain.narration import Line, pause_after_s, speed_of
from kdp_longform.domain.settings import NarrationSettings, VoiceSettings
from kdp_longform.infrastructure import kokoro_synth
from kdp_longform.infrastructure.config import (
    load_case_episode,
    load_case_profile,
    load_video_settings,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = PACKS / "story_v2.video_pack.json"
TIMING = NarrationSettings(lead_s=0.5, gap_s=0.3, tail_s=0.5, nudge_at=0.5)
VOICE = VoiceSettings("m.onnx", "v.bin", "a" * 64, "b" * 64, "af_test", 1.0, "en-us", 150.0)


def test_a_line_is_its_text_unless_its_speed_differs():
    plain, slow = "Good evening.", Line("Good evening.", 0.9, 400)
    assert Line(plain) == plain and plain == Line(plain) and hash(Line(plain)) == hash(plain)
    assert {plain: 1}[Line(plain, None, 300)] == 1  # a pause alone is no other sound
    assert slow != plain and plain != slow and slow != Line(plain, 1.1)
    assert slow == Line(plain, 0.9, 0) and hash(slow) == hash(Line(plain, 0.9, 0))
    assert (speed_of(slow), pause_after_s(slow)) == (0.9, 0.4)
    assert (speed_of(plain), pause_after_s(plain)) == (None, 0.0)


def test_the_cache_key_of_a_plain_line_is_unchanged_and_a_speed_changes_it():
    plain = speech_cache_key("Hello there.", VOICE, "kokoro-onnx 1")
    assert plain == speech_cache_key(Line("Hello there."), VOICE, "kokoro-onnx 1")
    assert plain == speech_cache_key(Line("Hello there.", 1.0), VOICE, "kokoro-onnx 1")
    assert plain != speech_cache_key(Line("Hello there.", 0.9), VOICE, "kokoro-onnx 1")
    # The pause is silence in the timeline, not in the clip.
    assert plain == speech_cache_key(Line("Hello there.", None, 900), VOICE, "kokoro-onnx 1")
    assert speech_cache_key(Line("Hello there.", 0.9), VOICE, "x") != speech_cache_key(
        Line("Hello there.", 0.8), VOICE, "x"
    )


def test_an_estimate_scales_with_the_line_speed():
    assert estimated_speech_s("one two three", 180) == pytest.approx(1.0)
    assert estimated_speech_s(Line("one two three", 0.5), 180, 1.0) == pytest.approx(2.0)
    assert estimated_speech_s(Line("one two three", 2.0), 180, 1.0) == pytest.approx(0.5)
    assert estimated_speech_s("one two three", 180, 0.8) == pytest.approx(1.0)


def test_the_synth_speaks_a_line_at_its_own_speed(tmp_path, monkeypatch):
    seen = []

    class Engine:
        def create(self, text, voice, speed, lang):
            seen.append((text, speed))
            return np.zeros(2400, dtype="float32"), 24000

    monkeypatch.setattr(kokoro_synth, "checked_model_files", lambda *_: (Path("m"), Path("v")))
    synth = kokoro_synth.KokoroSpeechSynth(tmp_path, tmp_path / "cache", VOICE)
    synth._engine = Engine()
    synth.clip("Plain line.")
    synth.clip(Line("Slow line.", 0.9, 500))
    synth.clip(Line("Slow line.", 0.9, 100))  # the same sound, so the cache serves it
    assert seen == [("Plain line.", 1.0), ("Slow line.", 0.9)]
    assert all(type(text) is str for text, _ in seen)
    assert synth.new_clips == 2


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def timings():
    return load_case_profile(PROFILE)


@pytest.fixture(scope="module")
def screens():
    return replace(
        load_case_episode(PROFILE),
        spotlights_per_puzzle=0,
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )


@pytest.fixture(scope="module")
def video():
    return load_video_settings(ROOT / "config" / "video.toml")


@pytest.fixture(scope="module")
def document(case_book, timings, screens, video):
    draft = draft_case_episode(
        case_book, 1, timings, screens, video, episode_id="case-001", seed=1,
        audience="general", style_id="cozy_mystery",
    )  # fmt: skip
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
    return data


def _parse(document, case_book, change):
    data = copy.deepcopy(document)
    change(data)
    return parse_case_spec(json.dumps(data), case_book)


def test_a_line_may_be_text_or_an_object_with_markers(case_book, document):
    def change(data):
        data["lines"]["intro"] = {"text": "Good evening.", "speed": 0.95, "pause_after_ms": 500}
        data["lines"]["board"] = {"text": "Look closely."}
        data["lines"]["hint_1"] = "A plain line."
        data["hook"] = {"text": "A hook.", "speed": 1.1}
        data["lines"]["outro"] = {"text": "Case closed.", "pause_after_ms": 0}
        data["rounds"][0]["lines"] = {"intro": {"text": "Round one.", "speed": 0.9}}

    spec = _parse(document, case_book, change)
    intro = spec.lines["intro"]
    assert isinstance(intro, Line)
    assert (str(intro), intro.speed, intro.pause_after_ms) == ("Good evening.", 0.95, 500)
    assert (spec.lines["board"].speed, spec.lines["board"].pause_after_ms) == (None, 0)
    assert type(spec.lines["hint_1"]) is str  # no marker, no change
    assert spec.hook.speed == 1.1 and spec.outro_line.pause_after_ms == 0
    assert spec.rounds[0].lines["intro"].speed == 0.9
    assert "Good evening." in [str(line) for line in spec.all_lines()]


@pytest.mark.parametrize(
    ("line", "match"),
    [
        ({"text": "x", "speed": 0.49}, "must be from 0.5 to 2"),
        ({"text": "x", "speed": 2.01}, "must be from 0.5 to 2"),
        ({"text": "x", "speed": "1"}, "expected a number"),
        ({"text": "x", "speed": True}, "expected a number"),
        ({"text": "x", "pause_after_ms": -1}, "at least 0"),
        ({"text": "x", "pause_after_ms": 5001}, "at most 5000"),
        ({"text": "x", "pause_after_ms": 1.5}, "expected an integer"),
        ({"text": "x", "pause_after_ms": "9"}, "expected an integer"),
        ({"text": "x", "volume": 2}, "unknown key"),
        ({"speed": 1.0}, "required field is missing"),
        ({"text": "", "speed": 1.0}, "must not be empty"),
        ({"text": "x" * 201}, "at most 200"),
        ({"text": "TODO: write it", "speed": 1.0}, "placeholder"),
    ],
)
def test_a_bad_marker_is_refused(case_book, document, line, match):
    with pytest.raises(PackError, match=match):
        _parse(document, case_book, lambda data: data["lines"].update(intro=line))


def test_the_title_is_no_spoken_line_so_it_takes_no_markers(case_book, document):
    with pytest.raises(PackError, match="expected a string"):
        _parse(document, case_book, lambda data: data.update(title={"text": "A title."}))


def test_a_made_for_kids_line_with_markers_has_no_comment_prompt(case_book, document):
    def change(data):
        data["audience"] = "made_for_kids"
        data["lines"]["intro"] = {"text": "Comment below.", "speed": 1.0}

    with pytest.raises(PackError, match="comment prompt"):
        _parse(document, case_book, change)


def test_a_pause_delays_the_next_line_of_its_screen_and_keeps_the_clip(
    case_book, document, timings, screens, video
):
    def plan_for(pause):
        def change(data):
            data["lines"]["intro"] = {"text": "Good evening.", "pause_after_ms": pause}

        spec = _parse(document, case_book, change)
        voice = Voiceover(TIMING, lambda text: 1.0)
        return spec, plan_case_episode(spec, case_book, timings, screens, video, voice)

    spec, quiet = plan_for(0)
    _, paused = plan_for(1500)

    # The opening screen says the intro, then the story, in one screen.
    mystery = case_book.story.mystery(1)

    def cue(plan, text):
        return next(item for item in plan.cues if item.text == text)

    assert cue(paused, "Good evening.").start_s == cue(quiet, "Good evening.").start_s
    assert cue(paused, "Good evening.").duration_s == 1.0
    story = spec.retold.get("opening", mystery.opening)
    assert cue(paused, story).start_s - cue(quiet, story).start_s == pytest.approx(1.5)
    assert paused.duration_s >= quiet.duration_s


def test_inline_markers_of_a_spec_never_reach_captions_or_the_script(
    case_book, document, timings, screens, video
):
    def change(data):
        data["lines"]["intro"] = "Good {pause 300} *evening*. {slow} Sit down."

    spec = _parse(document, case_book, change)
    assert spec.lines["intro"] == marked_line("Good {pause 300} *evening*. {slow} Sit down.")
    plan = plan_case_episode(
        spec, case_book, timings, screens, video, Voiceover(TIMING, lambda text: 1.0)
    )
    for text in (srt_text(plan.cues), script_text(plan)):
        assert "Good evening. Sit down." in text
        assert not any(marker in text for marker in ("*", "{", "}"))
