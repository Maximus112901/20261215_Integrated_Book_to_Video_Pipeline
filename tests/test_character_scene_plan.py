"""Character scenes in the case file plan (ADR 0011): where they sit and what they say."""

import json
from dataclasses import replace
from pathlib import Path

import pytest

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.config import load_case_episode, load_case_profile

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = ROOT / "tests" / "fixtures" / "video_pack" / "story_v2.video_pack.json"
TIMING = NarrationSettings(lead_s=0.5, gap_s=0.5, tail_s=1.0, nudge_at=0.5)


def words_s(text: str) -> float:
    return len(text.split()) * 0.5


VOICE = Voiceover(TIMING, words_s)


@pytest.fixture(scope="module")
def book():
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


def make_spec(book, profile, settings, **lines):
    draft = draft_case_episode(
        book, 1, *profile, settings, episode_id="case-001", seed=0,
        audience="general", style_id="cozy_mystery",
    )  # fmt: skip
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook line.")
    for key in data["lines"]:
        data["lines"][key] = f"Dummy {key} line."
    data["lines"]["verdict"] = "Dummy verdict line."
    for choice in data["rounds"]:
        for key in choice["lines"]:
            choice["lines"][key] = f"Dummy {key} line {choice['puzzle']}."
    for key, value in lines.items():
        if value is None:
            del data["lines"][key]  # every line key is optional
        else:
            data["lines"][key] = value
    return parse_case_spec(json.dumps(data), book)


def scenes_of(plan):
    return [segment for segment in plan.segments if segment.kind == "character_scene"]


def start_of(plan, segment):
    return sum(item.frames for item in plan.segments[: segment.index]) / plan.fps


def test_no_scene_unless_asked(book, profile, settings):
    spec = make_spec(book, profile, settings)
    assert scenes_of(plan_case_episode(spec, book, *profile, settings, VOICE)) == []


def test_two_scenes_sit_after_the_cold_open_and_at_the_sign_off(book, profile, settings):
    spec = make_spec(book, profile, settings)
    plan = plan_case_episode(spec, book, *profile, settings, None, scenes=True)
    first, second = scenes_of(plan)
    assert first.index == 1  # after the cold open
    assert plan.segments[0].round_plan.lead == "Who is the killer?"
    # Nothing delays the reveal: the second scene follows the closing screen (ADR 0021).
    assert plan.segments[second.index - 1].round_plan.kind == "outro"
    assert second is plan.segments[-1]
    # The closing screen shows the verdict that is said over it, not the later sign-off.
    assert plan.segments[second.index - 1].round_plan.lead == "Dummy verdict line."
    assert plan.segments[first.index + 1].round_plan.kind == "roadmap"
    for scene in (first, second):
        assert scene.scene.duration_s == settings.character.scene_s
        assert scene.scene.speaking is None  # a silent plan has no narrator
    assert [chapter.title for chapter in plan.chapters][0] == "Opening"


def test_scenes_add_no_chapter_and_no_text(book, profile, settings):
    spec = make_spec(book, profile, settings)
    without = plan_case_episode(spec, book, *profile, settings, VOICE)
    with_scenes = plan_case_episode(spec, book, *profile, settings, VOICE, scenes=True)
    assert [chapter.title for chapter in with_scenes.chapters] == [
        chapter.title for chapter in without.chapters
    ]
    # The narrator says the same lines, in the same order, with the same words.
    assert [cue.text for cue in with_scenes.cues] == [cue.text for cue in without.cues]


def test_the_scene_says_the_intro_and_sign_off_lines(book, profile, settings):
    spec = make_spec(book, profile, settings)
    plan = plan_case_episode(spec, book, *profile, settings, VOICE, scenes=True)
    by_text = {cue.text: cue for cue in plan.cues}
    for text, scene in zip(
        ("Dummy intro line.", "Dummy outro line."), scenes_of(plan), strict=True
    ):
        cue = by_text[text]
        begin = start_of(plan, scene)
        end = begin + scene.frames / plan.fps
        assert begin <= cue.start_s and cue.end_s <= end
        speaking = scene.scene.speaking
        assert speaking == pytest.approx((TIMING.lead_s, TIMING.lead_s + cue.duration_s))
    # The screen after a scene starts with the proof line, not the line the scene said.
    roadmap = plan.segments[scenes_of(plan)[0].index + 1]
    assert by_text["Dummy proof line."].start_s >= start_of(plan, roadmap)
    # The hook is a headline on screen. The narrator never says it (ADR 0021).
    assert "Dummy hook line." not in by_text
    assert [cue.text for cue in plan.cues].count("Dummy intro line.") == 1


def test_a_long_line_stretches_its_scene(book, profile, settings):
    spec = make_spec(book, profile, settings)
    slow = Voiceover(TIMING, lambda text: 20.0)  # every line takes 20 s
    plan = plan_case_episode(spec, book, *profile, settings, slow, scenes=True)
    first = scenes_of(plan)[0]
    assert first.scene.duration_s > settings.character.scene_s
    assert first.frames / plan.fps >= first.scene.speaking[1] + TIMING.tail_s - 1 / plan.fps


def test_a_scene_with_no_line_is_silent_and_the_screen_keeps_its_text(book, profile, settings):
    spec = make_spec(book, profile, settings, intro=None)
    plan = plan_case_episode(spec, book, *profile, settings, VOICE, scenes=True)
    assert scenes_of(plan)[0].scene.speaking is None
    texts = [cue.text for cue in plan.cues]
    assert "Dummy intro line." not in texts and "Dummy proof line." in texts
