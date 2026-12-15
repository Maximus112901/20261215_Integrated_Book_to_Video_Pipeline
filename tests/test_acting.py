"""Characters act with their feet still, and suspects all move alike (ADR 0020)."""

from pathlib import Path

import pytest

from kdp_longform.domain.acting import card_state, gesture_blend
from kdp_longform.domain.character import Character, CharacterPart, RigExpression, RigPose
from kdp_longform.domain.character_pose import IDENTITY
from kdp_longform.domain.character_scene import scene_frame
from kdp_longform.domain.figure import figure_parts
from kdp_longform.domain.score import rank_lines
from kdp_longform.infrastructure.config import load_video_settings

SETTINGS = load_video_settings(Path(__file__).parents[1] / "config" / "video.toml").character
FEET = ("torso", "foot_left")


def part(name: str, parent: str | None, swap: str | None = None, rest: bool = True):
    return CharacterPart(name, parent, "", "", "", (0.0, 0.0), 0, rest, swap)


def figure_of_test() -> Character:
    return Character(
        "tester",
        "Tester",
        "owner",
        (0, 0, 100, 200),
        "",
        "",
        "",
        (
            part("torso", None),
            part("foot_left", "torso"),
            part("head", "torso"),
            part("arm_left", "torso"),
            part("mouth_closed", "head", "mouth"),
            part("mouth_open", "head", "mouth", rest=False),
        ),
        poses=(
            RigPose("stand", (), (), ()),
            RigPose("wave", (("arm_left", 80.0),), (), ()),
        ),
        expressions=(RigExpression("neutral", ()),),
    )


@pytest.mark.parametrize("seconds", [0.0, 0.6, 1.2, 1.8, 5.0])
def test_breathing_in_a_character_scene_never_moves_the_feet(seconds):
    frame = scene_frame(figure_of_test(), seconds, True, SETTINGS)
    for name in FEET:
        assert frame.transforms[name] == pytest.approx(IDENTITY)


def test_a_breathing_still_figure_moves_the_head_and_not_the_feet():
    drawn = {
        item.part.name: item.matrix for item in figure_parts(figure_of_test(), "stand", lift=6)
    }
    assert drawn["head"][5] == pytest.approx(6.0)
    for name in FEET:
        assert drawn[name] == pytest.approx(IDENTITY)


def test_a_gesture_blends_from_standing_and_a_talking_mouth_swaps():
    character = figure_of_test()
    half = {
        item.part.name: item.matrix
        for item in figure_parts(
            character, "wave", blend=0.5, picks={"mouth": "mouth_open", "eyes": "eyes_closed"}
        )
    }
    full = {item.part.name: item.matrix for item in figure_parts(character, "wave")}
    assert 0 < half["arm_left"][1] < full["arm_left"][1]  # the sine of the arm's angle
    assert "mouth_open" in half and "mouth_closed" not in half  # an unknown pick is left out


def test_a_gesture_comes_in_steps_and_stays():
    assert gesture_blend(0.0, 1.0, 0.5, 4) == 0.0
    assert gesture_blend(1.25, 1.0, 0.5, 4) == 0.5
    assert gesture_blend(9.0, 1.0, 0.5, 4) == 1.0


def test_a_card_moves_by_its_place_only():
    first = [card_state(i / 10, 0, 0.7, False, SETTINGS) for i in range(100)]
    later = [card_state(i / 10, 1, 0.7, False, SETTINGS) for i in range(100)]
    assert first == [card_state(i / 10, 0, 0.7, False, SETTINGS) for i in range(100)]
    assert later[:90] == [card_state(i / 10 + 0.7, 0, 0.7, False, SETTINGS) for i in range(90)]


def test_the_ranks_cover_every_total_once():
    names, shares = ("Rookie", "Constable", "Chief"), (0.0, 0.35, 0.85)
    expected = ("0 to 13: Rookie", "14 to 33: Constable", "34 to 40: Chief")
    assert rank_lines(40, names, shares) == expected
    assert rank_lines(1, names, shares) == ("0: Rookie", "1: Chief")
