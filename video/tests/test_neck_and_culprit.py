"""The neck connector of a rig cut flat, and the culprit on the closing screen."""

import itertools
import re
from dataclasses import replace
from pathlib import Path

import pytest
from pack_contract.character import Character, CharacterPart, RigPose
from PIL import Image

from kdp_longform.domain.acting import card_key
from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.case_look import CaseLook
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.connector import Connector
from kdp_longform.domain.layout import build_screen_layout
from kdp_longform.infrastructure import case_files
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.config import ConfigError, load_video_settings
from kdp_longform.infrastructure.figure_composer import figure_svg
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.screen_composer import ScreenComposer

VIDEO_TOML = Path(__file__).parents[1] / "config" / "video.toml"
NECK = Connector("torso", (473, 322, 74, 44), 20, "#F8BE9C")


def test_the_connector_stays_in_its_box_and_uses_only_straight_lines():
    data = NECK.path_data()
    assert set(re.findall(r"[A-Za-z]", data)) == {"M", "L", "Z"}
    numbers = [float(item) for item in re.findall(r"-?\d+(?:\.\d+)?", data)]
    xs, ys = numbers[0::2], numbers[1::2]
    assert (min(xs), max(xs), min(ys), max(ys)) == (473, 547, 322, 366)


def test_the_connector_lies_just_below_its_part(tmp_path):
    svg = '<svg xmlns="http://www.w3.org/2000/svg"><path d="M 0 0 L 9 9 Z" fill="{}"/></svg>'
    parts = []
    for name, z, fill in (("hair", 5, "#111111"), ("torso", 20, "#222222")):
        (tmp_path / f"{name}.svg").write_text(svg.format(fill), encoding="utf-8")
        parts.append(CharacterPart(name, None, f"{name}.svg", "", "", (0, 0), z, True, None))
    character = Character(
        "x",
        "X",
        "owner",
        (0, 0, 1024, 1536),
        "",
        "",
        "",
        tuple(parts),
        poses=(RigPose("stand", (), (), ()),),
    )
    rig = CharacterRig(character, str(tmp_path), NECK)
    drawn = figure_svg(rig, "stand").decode()
    assert re.findall(r'fill="(#\w+)"', drawn) == ["#111111", "#F8BE9C", "#222222"]
    assert "#F8BE9C" not in figure_svg(replace(rig, connector=None), "stand").decode()


def test_the_stored_config_has_the_detectives_connector():
    settings = load_video_settings(VIDEO_TOML)
    assert settings.neck_connectors["auburn-curls"].under == "torso"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ('fill = "#F8BE9C"', 'fill = "url(x)"'),
        ("radius = 20", "radius = 200"),
        ("box = [473, 322, 74, 44]", "box = [473, 322, 74]"),
        ('under = "torso"', 'under = ""'),
        ('under = "torso"', 'under = "torso"\nextra = 1'),
    ],
)
def test_a_bad_connector_is_refused(tmp_path, old, new):
    text = VIDEO_TOML.read_text(encoding="utf-8")
    assert old in text
    path = tmp_path / "video.toml"
    path.write_text(text.replace(old, new), encoding="utf-8")
    with pytest.raises(ConfigError):
        load_video_settings(path)


STATES = [
    card_key(False, blink, raised) for blink, raised in itertools.product((False, True), repeat=2)
]


def test_every_suspect_gets_the_same_full_body_pictures(tmp_path, monkeypatch):
    calls: dict[str, list] = {}

    def draw(rig, pose, expression, height, **motion):
        calls.setdefault(rig.character.name, []).append((pose, expression, height, motion))
        picture = Image.new("RGBA", (40, 80))
        picture.paste((200, 0, 0, 255), (10, 10, 30, 70))
        return picture

    monkeypatch.setattr(case_files.figure_composer, "draw_figure", draw)

    class Mystery:
        number = 1
        suspects = ("Cook", "Baker")

    rigs = [
        CharacterRig(Character(name, name, "case", (0, 0, 1, 1), "", "", "", (), "suspect", 1), "")
        for name in Mystery.suspects
    ]
    figures = case_files._suspect_figures(tmp_path, Mystery, rigs, "sad", 6.0)
    assert calls["Cook"] == calls["Baker"]
    assert {(pose, face) for pose, face, _height, _motion in calls["Cook"]} == {("stand", "sad")}
    assert sorted(figures["Cook"]) == sorted(STATES)


def _closing_screen(tmp_path, settings, theme, fonts, culprit):
    Image.new("RGB", (192, 108), "#335544").save(tmp_path / "room.png")
    figure = Image.new("RGBA", (100, 300), (200, 0, 0, 255))
    figure.save(tmp_path / "body.png")
    look = CaseLook(
        "case",
        "palette",
        "room",
        "frame",
        backdrops=(str(tmp_path / "room.png"),),
        body_states={"Cook": dict.fromkeys(STATES, str(tmp_path / "body.png"))},
    )
    plan = CaseScreenPlan(
        "outro",
        "Case closed",
        "Port",
        12.0,
        lead="The case is closed, and the kettle is still warm. Mind how you go.",
        text="60 puzzles · 6 mysteries",
        culprit=culprit,
    )
    scenery = CaseScenery(look, 0, settings.case_look)
    layout = build_screen_layout(settings, False)
    return layout, ScreenComposer(
        plan, "From: A Book", settings, theme, fonts, layout, None, scenery
    )


def test_the_culprit_stands_beside_the_closing_text(tmp_path, settings, theme, font_folder):
    layout, composer = _closing_screen(tmp_path, settings, theme, FontRegistry(font_folder), "Cook")
    box, body = composer.culprit_box(), layout.body
    assert box.right <= body.right and box.bottom <= body.bottom and box.y >= body.y
    for text_box, _role, _block in composer._blocks.values():
        assert text_box.right <= box.x
    frame = composer.frame(1.0)
    assert frame.getpixel((round(box.x + box.w / 2), round(box.bottom - 20))) == (200, 0, 0)
    assert [item for item in composer.drawn_text if item.name == "culprit"]


def test_a_culprit_without_a_figure_leaves_the_closing_screen_as_it_was(
    tmp_path, settings, theme, font_folder
):
    layout, composer = _closing_screen(tmp_path, settings, theme, FontRegistry(font_folder), "")
    assert composer._blocks["lead"][0].w == layout.body.w


def _opening_screen(tmp_path, settings, theme, fonts, story_dim):
    Image.new("RGB", (192, 108), "#ffffff").save(tmp_path / "room.png")
    look = CaseLook("case", "palette", "room", "frame", backdrops=(str(tmp_path / "room.png"),))
    plan = CaseScreenPlan(
        "opening",
        "Port",
        "The crime scene",
        12.0,
        lead="A cold night at the port.",
        text="The lamp was still warm when the cook found the door open.",
        names=(("Cook", "Baker"),),
    )
    case_look = replace(settings.case_look, story_dim=story_dim)
    scenery = CaseScenery(look, 0, case_look)
    layout = build_screen_layout(settings, False)
    return ScreenComposer(plan, "From: A Book", settings, theme, fonts, layout, None, scenery)


def test_the_story_opening_keeps_the_crime_scene_visible(tmp_path, settings, theme, font_folder):
    """Backdrop hidden (owner, 2026-12-09): below the text panel the scene is as bright as
    `story_dim` says, and not as dark as a board's backdrop."""
    fonts = FontRegistry(font_folder)
    brighter = _opening_screen(tmp_path, settings, theme, fonts, 0.8)._background
    darker = _opening_screen(tmp_path, settings, theme, fonts, 0.3)._background
    corner = (settings.stage.width - 40, settings.stage.height // 2)
    assert brighter.getpixel(corner)[0] > darker.getpixel(corner)[0] + 60
    assert settings.case_look.story_dim > settings.case_look.screen_dim
