"""Pose maths and the scene track of a rigged character (ADR 0011). Pure, no files."""

import json
import math
from pathlib import Path

import pytest
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.domain.acting import MOUTH_CYCLE
from kdp_longform.domain.character_pose import (
    IDENTITY,
    PartPose,
    chosen_swaps,
    local_matrix,
    multiply,
    part_transforms,
)
from kdp_longform.domain.character_scene import scene_frame

FIXTURES = Path(__file__).parent / "fixtures"
SIZES = frozenset({12, 13, 15, 17})


@pytest.fixture
def character():
    data = json.loads((FIXTURES / "pack" / "video_pack.json").read_text(encoding="utf-8"))
    data["assets"]["characters"] = json.loads(
        (PACKS / "characters_block.json").read_text(encoding="utf-8")
    )
    data["assets"] = dict(sorted(data["assets"].items()))
    return parse_pack(json.dumps(data), video_grid_sizes=SIZES).characters[0]


def apply(matrix, point):
    a, b, c, d, e, f = matrix
    return (a * point[0] + c * point[1] + e, b * point[0] + d * point[1] + f)


def close(left, right):
    return all(math.isclose(x, y, abs_tol=1e-9) for x, y in zip(left, right, strict=True))


def test_rest_pose_is_the_identity_for_every_part(character):
    for matrix in part_transforms(character, {}).values():
        assert close(matrix, IDENTITY)


def test_pivot_stays_put_when_a_part_turns():
    matrix = local_matrix(PartPose(angle=37), (512, 395))
    assert close(apply(matrix, (512, 395)), (512, 395))


def test_clockwise_quarter_turn_moves_a_point_right_of_the_pivot_down():
    matrix = local_matrix(PartPose(angle=90), (0, 0))
    assert close(apply(matrix, (10, 0)), (0, 10))


def test_offset_moves_the_pivot():
    matrix = local_matrix(PartPose(dx=3, dy=-4), (100, 100))
    assert close(apply(matrix, (100, 100)), (103, 96))


def test_child_follows_the_parent(character):
    # The torso moves down 10, so the head (child) moves down 10 as well.
    matrices = part_transforms(character, {"torso": PartPose(dy=10)})
    assert close(apply(matrices["head"], (50, 50)), (50, 60))


def test_child_turn_adds_to_the_parent_turn(character):
    matrices = part_transforms(character, {"torso": PartPose(angle=10), "head": PartPose(angle=5)})
    expected = multiply(
        local_matrix(PartPose(angle=10), (512, 700)),
        local_matrix(PartPose(angle=5), (512, 395)),
    )
    assert close(matrices["head"], expected)


def test_unknown_part_in_a_pose_is_an_error(character):
    with pytest.raises(ValueError, match="tail"):
        part_transforms(character, {"tail": PartPose()})


def test_swaps_show_the_rest_part_by_default(character):
    assert chosen_swaps(character, {}) == {
        "torso",
        "head",
        "eyes_open",
        "mouth_closed",
    }


def test_swap_pick_replaces_only_its_group(character):
    shown = chosen_swaps(character, {"eyes": "eyes_closed"})
    assert "eyes_closed" in shown and "eyes_open" not in shown and "mouth_closed" in shown


def test_swap_rejects_a_part_of_another_group(character):
    with pytest.raises(ValueError):
        chosen_swaps(character, {"eyes": "mouth_open"})
    with pytest.raises(ValueError):
        chosen_swaps(character, {"hands": "x"})


def test_scene_frame_is_repeatable(character, settings):
    first = scene_frame(character, 1.234, True, settings.character)
    second = scene_frame(character, 1.234, True, settings.character)
    assert first == second


def test_first_frame_has_open_eyes_and_the_blink_comes_later(character, settings):
    cfg = settings.character
    assert "eyes_open" in scene_frame(character, 0.0, False, cfg).shown
    during = scene_frame(character, cfg.blink_every_s + cfg.blink_s / 2, False, cfg)
    assert "eyes_closed" in during.shown and "eyes_open" not in during.shown
    after = scene_frame(character, cfg.blink_every_s + cfg.blink_s * 2, False, cfg)
    assert "eyes_open" in after.shown


def test_mouth_moves_only_while_speaking(character, settings):
    cfg = settings.character
    silent = {scene_frame(character, i * cfg.mouth_step_s, False, cfg).shown for i in range(8)}
    assert all("mouth_closed" in shown for shown in silent)
    spoken = {
        next(
            name
            for name in scene_frame(character, i * cfg.mouth_step_s + 0.01, True, cfg).shown
            if name.startswith("mouth")
        )
        for i in range(len(MOUTH_CYCLE))
    }
    assert spoken <= set(MOUTH_CYCLE) and len(spoken) > 1


def test_something_moves_between_every_two_frames(character, settings):
    # ADR 0008: no dead frames. Idle motion alone must change the picture each frame.
    fps = 30
    frames = [scene_frame(character, i / fps, False, settings.character) for i in range(8 * fps)]
    assert all(left != right for left, right in zip(frames, frames[1:], strict=False))


def test_missing_parts_are_skipped_not_invented(character, settings):
    # The fixture has no arms: the track must not name them (a pose with an unknown part fails).
    frame = scene_frame(character, 2.0, True, settings.character)
    assert set(frame.transforms) == {part.name for part in character.parts}


def test_upper_arm_swing_moves_the_arm_but_stays_modest(settings):
    # The factory closed the armpit notch in the rig (pack re-exported 2026-12-06), so the old
    # 1.5 degree cap is gone. The swing stays modest so the sleeve does not lift off the coat.
    # The swing must stay above 0: the arm still moves, so the frame is not dead (ADR 0008).
    assert 0 < settings.character.arm_deg <= 5.0
