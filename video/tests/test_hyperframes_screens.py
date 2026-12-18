"""Story screens and moments on the HyperFrames page (ADR 0028). No browser runs here."""

import json
from dataclasses import replace

import pytest
import test_case_episode as episodes
import test_moment_scenes as scenes
from PIL import Image

from kdp_longform.application.case_drafter import pick_spotlights
from kdp_longform.domain.layout import build_screen_layout
from kdp_longform.domain.moment import Actor, Keyframe
from kdp_longform.domain.moment_motion import actor_frame, ease_out_back, reaction_at
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.moment_page import write_moment_project
from kdp_longform.infrastructure.moment_stage import MomentStage
from kdp_longform.infrastructure.screen_composer import ScreenComposer
from kdp_longform.infrastructure.segment_renderer import uses_hyperframes
from kdp_longform.infrastructure.shared_assets import fonts_dir
from kdp_longform.infrastructure.story_page import screen_events, screen_layers, write_story_project

ROOT = scenes.ROOT
case_book, timings = episodes.case_book, episodes.timings  # their fixtures
screens, document, episode = episodes.screens, episodes.document, episodes.episode


def _composer(plan, settings, theme):
    layout = build_screen_layout(settings, False)
    fonts = FontRegistry(fonts_dir(ROOT))
    return ScreenComposer(plan, "From: A Book on Amazon", settings, theme, fonts, layout), layout


def _screen_plans(episode):
    """One plan of each kind that the case screen composer draws."""
    found = {}
    for plan in episodes._plans(episode):
        if getattr(plan, "kind", "") not in ("", "clue", "pov_caption", "game"):
            found.setdefault(plan.kind, plan)
    return list(found.values())


def test_the_layers_stack_up_to_the_picture_of_the_composer(episode, settings, theme):
    plans = _screen_plans(episode)
    assert {"opening", "board", "hint", "solution"} <= {plan.kind for plan in plans}
    for plan in plans:
        composer, _layout = _composer(plan, settings, theme)
        background, layers = screen_layers(composer, plan, 0.0, plan.duration_s)
        stacked = background.convert("RGBA")
        for layer in layers:
            stacked.alpha_composite(layer["image"], (layer["x"], layer["y"]))
        last = max(settled for at, settled, _ in screen_events(plan) if at <= plan.duration_s)
        wanted = composer.frame(last, moving=False).convert("RGB")
        assert stacked.convert("RGB").tobytes() == wanted.tobytes(), plan.kind


def test_a_later_part_of_a_screen_does_not_bring_its_layers_in_again(episode, settings, theme):
    plan = next(plan for plan in _screen_plans(episode) if plan.kind == "board")
    composer, _layout = _composer(plan, settings, theme)
    start_s = plan.duration_s / 2
    _background, layers = screen_layers(composer, plan, start_s, plan.duration_s)
    assert all(layer["enter"] == "none" for layer in layers if layer["at"] < start_s)


def test_a_story_page_is_filled(tmp_path, episode, settings, theme):
    plan = _screen_plans(episode)[0]
    composer, layout = _composer(plan, settings, theme)
    gsap = tmp_path / "gsap.min.js"
    gsap.write_text("// stand-in", encoding="utf-8")
    project = tmp_path / "page"
    write_story_project(
        project,
        composer,
        plan,
        frames=30,
        settings=settings,
        theme=theme,
        layout=layout,
        gsap=gsap,
        seed=1,
    )
    assert "{{" not in (project / "index.html").read_text(encoding="utf-8")
    text = (project / "story-data.js").read_text(encoding="utf-8")
    data = json.loads(text.removeprefix("window.STORY_DATA = ").rstrip().removesuffix(";"))
    assert len(data["bar"]["shares"]) == 30
    for layer in data["layers"]:
        assert (project / "assets" / layer["file"]).is_file()


def _actor():
    return Actor(
        "detective",
        "right",
        1.0,
        (
            Keyframe(0.0, 0.2, 0.9, "stand", "neutral"),
            Keyframe(2.0, 0.6, 0.9, "point", "surprised"),
            Keyframe(4.0, 0.6, 0.9, "point", "surprised"),
        ),
    )


def test_a_pose_eases_into_the_next_and_a_walk_bobs():
    actor = _actor()
    assert ease_out_back(0.0) == pytest.approx(0.0)
    assert ease_out_back(1.0) == pytest.approx(1.0)
    walking = actor_frame(actor, 0.6)
    assert 0.2 < walking.x < 0.6
    assert walking.bob_px > 0 and walking.legs != 0
    turning = actor_frame(actor, 2.1)
    assert (turning.from_pose, turning.pose) == ("stand", "point")
    assert 0 < turning.blend < 1
    assert actor_frame(actor, 3.5).blend == 1.0
    assert actor_frame(actor, 5.0) is None
    assert reaction_at(actor) == 2.0


def test_a_moment_page_holds_a_frame_of_data_for_every_frame(tmp_path, settings, theme):
    gsap = tmp_path / "gsap.min.js"
    gsap.write_text("// stand-in", encoding="utf-8")
    silhouette = Actor("silhouette", "left", 1.0, _actor().keyframes)
    project = tmp_path / "page"
    write_moment_project(
        project,
        scenes._moment((silhouette,)),
        frames=120,
        stage=MomentStage(tmp_path, scenes.RULES, placeholders=True),
        badge_text="From: A Book on Amazon",
        settings=settings,
        theme=theme,
        fonts=FontRegistry(fonts_dir(ROOT)),
        layout=build_screen_layout(settings, False),
        rig=None,
        art=None,
        gsap=gsap,
        accent=theme.colors["accent"],
    )
    text = (project / "moment-data.js").read_text(encoding="utf-8")
    data = json.loads(text.removeprefix("window.MOMENT_DATA = ").rstrip().removesuffix(";"))
    assert len(data["shots"]) == 120 and len(data["actors"][0]["frames"]) == 120
    assert Image.open(project / "assets" / "badge.png").getbbox() is not None


def test_a_timed_word_is_not_called_twice_in_a_video(case_book):
    puzzle = case_book.puzzles[0]
    grid_id = puzzle.grids[0].grid_id
    first = pick_spotlights(puzzle, grid_id, 3, 0)
    second = pick_spotlights(puzzle, grid_id, 3, 0, frozenset(first))
    assert not set(first) & set(second)


def test_a_board_with_a_new_item_card_takes_a_last_picture_when_it_is_sharp(episode):
    board = next(plan for plan in _screen_plans(episode) if plan.kind == "board")
    plan = replace(board, highlight_new=True, item_tags=("x",))
    assert (1.2, 1.2, "tick") in screen_events(plan, 1.2)


def test_a_story_screen_costs_capture_workers_only_with_a_look(episode):
    segment = next(
        segment
        for segment in episode.segments
        if segment.kind == "case_screen" and segment.round_plan.kind == "board"
    )
    assert uses_hyperframes(segment, True)
    assert not uses_hyperframes(segment, False)
