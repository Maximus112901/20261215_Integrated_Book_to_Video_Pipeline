"""Moment scenes inside an acts video (ADR 0011): the planner hook, the plates and the actor."""

import json
from hashlib import sha256

import pytest
import test_acts
from pack_contract.story import ClueFact
from PIL import Image

from kdp_longform.application.case_planner import Voiceover, plan_case_episode, spoken_texts
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.speech import estimated_speech_s
from kdp_longform.domain.case_board import clue_subjects
from kdp_longform.domain.episode_plan import SegmentSpec
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.moment import Actor, Keyframe, Moment, Shot
from kdp_longform.infrastructure import moment_stage
from kdp_longform.infrastructure.config import (
    load_audio_settings,
    load_case_episode,
    load_case_profile,
)
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.moment_files import load_moment_rules
from kdp_longform.infrastructure.segment_renderer import frame_source
from kdp_longform.infrastructure.shared_assets import fonts_dir

ROOT = test_acts.ROOT
book, sample = test_acts.book, test_acts.sample  # its fixtures
RULES = load_moment_rules(ROOT / "config" / "moments.toml")
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"


def _spec(sample, beat="discovery", seconds=10.0, lines=("discovery",)):
    raw = json.loads(json.dumps(sample))
    raw["lines"]["discovery"] = "I find the cup."
    shot = {"plate": "galley-wide", "camera": "push", "seconds": seconds, "transition": "cut"}
    raw["moments"] = [{"id": "m1", "beat": beat, "shots": [shot], "narration_lines": list(lines)}]
    return raw


def _plan(book, settings, raw):
    spec = parse_case_spec(json.dumps(raw), book, moment_rules=RULES)
    audio = load_audio_settings(ROOT / "config" / "audio.toml")
    speed = audio.voice.speech_wpm, audio.voice.speed
    return plan_case_episode(
        spec,
        book,
        load_case_profile(PROFILE),
        load_case_episode(PROFILE),
        settings,
        # A silent plan of this sample has chapters under YouTube's minimum.
        Voiceover(audio.narration, lambda text: estimated_speech_s(text, *speed)),
    )


@pytest.mark.parametrize(("beat", "place"), [("opening", 0), ("discovery", 1)])
def test_a_moment_plays_at_its_beat_of_the_opening(book, settings, sample, beat, place):
    plan = _plan(book, settings, _spec(sample, beat))
    kinds = [segment.kind for segment in plan.segments]
    found = kinds.index("moment")
    # "opening" plays first. "discovery" plays between the hook screen and the case board.
    board = next(
        i for i, s in enumerate(plan.segments) if s.round_plan and s.round_plan.kind == "board"
    )
    assert found == 0 if place == 0 else 0 < found == board - 1
    moment = plan.segments[found]
    assert (moment.moment.moment_id, moment.frames) == ("m1", 10 * settings.stage.fps)


def test_a_beat_with_no_place_is_refused(book, settings, sample):
    with pytest.raises(PlanError, match="only the beats"):
        _plan(book, settings, _spec(sample, "reveal"))


def test_lines_longer_than_the_shots_are_refused(book, settings, sample):
    raw = _spec(sample, seconds=3.0)
    raw["lines"]["discovery"] = " ".join(["slowly"] * 20) + "."
    with pytest.raises(PlanError, match="longer than"):
        _plan(book, settings, raw)


def _frames(tmp_path, settings, theme, moment, **stage):
    plan_segment = _segment(moment, settings)
    return frame_source(
        plan_segment,
        "From: A Book on Amazon",
        settings,
        theme,
        FontRegistry(fonts_dir(ROOT)),
        moments=moment_stage.MomentStage(tmp_path, RULES, **stage),
    )


def _segment(moment, settings):
    return SegmentSpec(0, "moment", settings.stage.fps * 4, "Scene", moment=moment)


def _moment(actors=()):
    shot = Shot("galley-wide", "push", 4.0, "cut")
    return Moment("m1", "discovery", (shot,), actors, (), (), False, ())


def test_a_missing_plate_stops_before_any_frame_and_a_draft_may_use_placeholders(
    tmp_path, settings, theme
):
    with pytest.raises(PlanError, match="cannot read"):
        _frames(tmp_path, settings, theme, _moment())
    frame = _frames(tmp_path, settings, theme, _moment(), placeholders=True)(0)
    assert frame.size == (settings.stage.width, settings.stage.height)


def test_an_approved_plate_is_drawn_and_read_once(tmp_path, settings, theme):
    folder = tmp_path / "assets" / "plates"
    folder.mkdir(parents=True)
    picture = folder / "galley-wide.png"
    Image.new("RGB", (192, 108), (0, 200, 0)).save(picture)
    (folder / "LICENCES.toml").write_text(
        '[[file]]\npath = "galley-wide.png"\nlicence = "owner"\nsource = "Gemini"\n'
        'commercial_use = true\nvideo_use = true\naccessed = "2026-12-19"\n',
        encoding="utf-8",
    )
    approved = frozenset(
        {("assets/plates/galley-wide.png", sha256(picture.read_bytes()).hexdigest())}
    )
    make_frame = _frames(tmp_path, settings, theme, _moment(), approvals=approved)
    picture.unlink()  # every plate was read when the source was built
    assert make_frame(0).getpixel((5, 5)) == (0, 200, 0)


def test_a_detective_actor_is_the_rig_in_the_keyframe_pose(tmp_path, settings, theme, monkeypatch):
    frames = (Keyframe(0.0, 0.5, 0.9, "point", "smile"), Keyframe(4.0, 0.5, 0.9, "point", "smile"))
    actor = Actor("detective", "right", 1.0, frames)
    with pytest.raises(PlanError, match="rig"):
        _frames(tmp_path, settings, theme, _moment((actor,)), placeholders=True)
    drawn = []

    def fake_figure(rig, pose, expression, height_px):
        drawn.append((rig, pose, expression))
        return Image.new("RGBA", (10, height_px), (255, 0, 0, 255))

    monkeypatch.setattr(moment_stage, "draw_figure", fake_figure)
    moment_stage.rig_actor("the rig")(actor, "point", "smile", 100)
    assert drawn == [("the rig", "point", "smile")]


@pytest.mark.parametrize(
    ("fact", "subjects"),
    [
        (ClueFact("motive", ("Butler", "Debt")), (("suspect", "Butler"),)),
        (ClueFact("not_method", ("Tonic", "Warming")), (("item", "Tonic"),)),
        (ClueFact("at", ("Butler", "Library")), (("suspect", "Butler"), ("place", "Library"))),
    ],
)
def test_a_case_note_shows_only_the_names_it_has_a_card_for(fact, subjects):
    assert clue_subjects(fact) == subjects


def test_collecting_the_lines_of_an_acts_video_ignores_chapter_lengths(book, settings, sample):
    spec = parse_case_spec(json.dumps(_spec(sample)), book, moment_rules=RULES)
    said = spoken_texts(
        spec,
        book,
        load_case_profile(PROFILE),
        load_case_episode(PROFILE),
        settings,
        load_audio_settings(ROOT / "config" / "audio.toml").narration,
        themed=True,
    )
    assert "I find the cup." in said
