"""figgen (ADR 0013): spec validation, determinism, joint geometry and a render smoke test."""

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from figgen.figure import compose, figure_svg
from figgen.rigfile import export_rig, load_parts
from figgen.sheet import sheet_svg
from figgen.skeleton import layout_for, solve
from figgen.spec import SpecError, load_spec, parse_spec
from figgen.vocab import load_expressions, load_poses

SPEC_DIR = Path(__file__).resolve().parents[1] / "scripts" / "figgen" / "specs"
SPECS = sorted(SPEC_DIR.glob("*.toml"))


def _raw() -> dict:
    import tomllib

    return tomllib.loads(SPECS[0].read_text(encoding="utf-8"))


@pytest.mark.parametrize("spec_path", SPECS, ids=lambda path: path.stem)
def test_every_pose_and_expression_is_well_formed_svg(spec_path):
    spec = load_spec(spec_path)
    for pose in load_poses().values():
        ET.fromstring(figure_svg(spec, pose))
    for expression in load_expressions():
        ET.fromstring(figure_svg(spec, None, expression))
    ET.fromstring(sheet_svg(spec, load_poses()))


def test_same_spec_gives_identical_bytes():
    spec = load_spec(SPECS[-1])  # the curly one draws from the seed
    assert figure_svg(spec, None) == figure_svg(spec, None)


def test_seed_changes_curly_hair():
    data = {**_raw(), "hair_style": "curly", "seed": 1}
    other = {**data, "seed": 2}
    assert figure_svg(parse_spec(data), None) != figure_svg(parse_spec(other), None)


def test_arm_bones_keep_their_length_in_every_pose():
    spec = load_spec(SPECS[0])
    layout = layout_for(spec)
    for pose in load_poses().values():
        joints = solve(layout, pose["turns"])
        for side in ("right", "left"):
            upper = math.dist(joints.shoulder[side], joints.elbow[side])
            fore = math.dist(joints.elbow[side], joints.wrist[side])
            assert upper == pytest.approx(layout.upper_arm)
            assert fore == pytest.approx(layout.forearm)


def test_stand_lowers_the_arms_and_wave_raises_the_right_one():
    layout = layout_for(load_spec(SPECS[0]))
    poses = load_poses()
    standing = solve(layout, poses["stand"]["turns"])
    assert standing.wrist["right"][1] > standing.shoulder["right"][1] + 300
    waving = solve(layout, poses["wave"]["turns"])
    assert waving.wrist["right"][1] < waving.shoulder["right"][1]


def test_figure_stands_on_the_floor_line():
    spec = load_spec(SPECS[0])
    assert layout_for(spec).top_y == pytest.approx(1400 - spec.height_heads * 150)


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"surprise": 1}, "unknown spec keys"),
        ({"hair_style": "mohawk"}, "hair_style"),
        ({"height_heads": 20}, "height_heads"),
        ({"features": ["wings"]}, "unknown features"),
        ({"palette": {"skin": "#ffffff"}}, "palette keys"),
    ],
)
def test_bad_specs_are_rejected_not_repaired(change, message):
    with pytest.raises(SpecError, match=message):
        parse_spec({**_raw(), **change})


def test_bad_colour_is_rejected():
    data = _raw()
    data["palette"] = {**data["palette"], "skin": "red"}
    with pytest.raises(SpecError, match="palette.skin"):
        parse_spec(data)


def test_missing_key_is_rejected():
    data = _raw()
    del data["outfit"]
    with pytest.raises(SpecError, match="missing spec keys"):
        parse_spec(data)


def test_png_preview_renders_when_pymupdf_is_present():
    pytest.importorskip("pymupdf")
    from figgen.render import svg_to_png

    png = svg_to_png(figure_svg(load_spec(SPECS[0]), None), 256)
    assert png.startswith(b"\x89PNG")


REQUIRED_SWAPS = {
    "eyes": {"eyes_open", "eyes_closed", "eyes_wide", "eyes_narrow"},
    "mouth": {
        "mouth_closed",
        "mouth_open",
        "mouth_wide",
        "mouth_smile",
        "mouth_frown",
        "mouth_sneer",
        "mouth_side",
    },
    "brows": {"brows_neutral", "brows_raised", "brows_angry", "brows_sad", "brows_skew"},
    "hand_left": {"hand_left_open", "hand_left_fist", "hand_left_point"},
    "hand_right": {"hand_right_open", "hand_right_fist", "hand_right_point"},
}


@pytest.mark.parametrize("spec_path", SPECS, ids=lambda path: path.stem)
def test_exported_rig_has_the_parts_and_swap_groups_of_the_shared_vocabulary(spec_path, tmp_path):
    spec = load_spec(spec_path)
    parts = load_parts(export_rig(spec, tmp_path))
    groups = {}
    for name, part in parts.items():
        if part.swap:
            groups.setdefault(part.swap, set()).add(name)
    assert groups == REQUIRED_SWAPS
    for name in ("torso", "head", "arm_left", "forearm_right", "leg_upper_left", "foot_right"):
        assert name in parts
    for part in parts.values():  # one exact swap state is drawn at rest per group
        assert part.parent is None or part.parent in parts
    for group, names in REQUIRED_SWAPS.items():
        assert sum(parts[name].rest for name in names) == 1, group
    for pose in load_poses().values():  # every pose and face of poses.toml names real parts
        compose(parts, pose)


@pytest.mark.parametrize("spec_path", SPECS, ids=lambda path: path.stem)
def test_exported_rig_draws_the_same_figure_as_the_preview(spec_path, tmp_path):
    spec = load_spec(spec_path)
    parts = load_parts(export_rig(spec, tmp_path))
    for pose in load_poses().values():
        for expression in load_expressions():
            assert compose(parts, pose, expression, spec.id) == figure_svg(
                spec, pose, expression
            ).removeprefix(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1536">'
            ).removesuffix("</svg>")


def test_exported_licences_list_every_file_and_hold_no_likeness_record(tmp_path):
    import tomllib

    folder = export_rig(load_spec(SPECS[0]), tmp_path)
    licences = tomllib.loads((folder / "LICENCES.toml").read_text(encoding="utf-8"))
    listed = {entry["file"] for entry in licences["asset"]}
    assert listed == {path.name for path in folder.glob("*.svg")}
    assert all(entry["licence"] == "claude-drawn" for entry in licences["asset"])
    assert all("likeness" not in entry for entry in licences["asset"])  # the owner's alone


def test_a_pose_naming_a_missing_part_is_refused(tmp_path):
    parts = load_parts(export_rig(load_spec(SPECS[0]), tmp_path))
    with pytest.raises(KeyError, match="does not have"):
        compose(parts, {"turns": {"tail": 10}})


# ---- Phase 2: views, sitting and the walk cycle ----

from figgen.views import VIEWS, build_view_parts  # noqa: E402
from figgen.vocab import poses_for_view  # noqa: E402


def _world(parts, turns, name):
    """Where a part's pivot lands after a pose: each ancestor's turn moves it, nearest first."""
    x, y = parts[name].pivot
    node = parts[name].parent
    while node:
        angle = math.radians(turns.get(node, 0.0))
        pivot_x, pivot_y = parts[node].pivot
        dx, dy = x - pivot_x, y - pivot_y
        x = pivot_x + dx * math.cos(angle) - dy * math.sin(angle)
        y = pivot_y + dx * math.sin(angle) + dy * math.cos(angle)
        node = parts[node].parent
    return x, y


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("spec_path", SPECS, ids=lambda path: path.stem)
def test_every_view_draws_every_pose_as_well_formed_svg(spec_path, view):
    spec = load_spec(spec_path)
    for pose in poses_for_view(view).values():
        ET.fromstring(figure_svg(spec, pose, "neutral", view))
    ET.fromstring(sheet_svg(spec, poses_for_view(view), view))


@pytest.mark.parametrize("view", VIEWS)
def test_every_view_keeps_the_hand_swap_groups_and_the_front_part_names(view):
    spec = load_spec(SPECS[0])
    parts = build_view_parts(spec, view)
    assert {name for name in build_view_parts(spec, "front") if name.startswith("hand_")} == {
        name for name in parts if name.startswith("hand_")
    }
    for group in ("hand_left", "hand_right"):
        assert {n for n, part in parts.items() if part.swap == group} == REQUIRED_SWAPS[group]
    if view == "back":  # no face from behind
        assert not any(name.startswith(("eyes_", "mouth_", "brows_")) for name in parts)
    else:
        assert {n for n, part in parts.items() if part.swap == "mouth"} == REQUIRED_SWAPS["mouth"]


def test_back_view_mirrors_the_arms_and_negates_the_shared_turns():
    spec = load_spec(SPECS[0])
    front, back = build_view_parts(spec, "front"), build_view_parts(spec, "back")
    assert front["arm_right"].pivot[0] < 512 < back["arm_right"].pivot[0]
    assert poses_for_view("back")["wave"]["turns"]["arm_right"] == -70


def test_seated_figure_keeps_its_feet_on_the_floor_and_its_knees_forward():
    parts = build_view_parts(load_spec(SPECS[0]), "side")
    pose = poses_for_view("side")["sit"]
    turns = dict(pose["turns"])
    for side in ("right", "left"):
        turns[f"foot_{side}"] = -(turns[f"leg_upper_{side}"] + turns[f"leg_lower_{side}"])
    thigh = math.dist(parts["leg_upper_right"].pivot, parts["leg_lower_right"].pivot)
    stand_ankle = parts["foot_right"].pivot
    _, seated_y = _world(parts, turns, "foot_right")
    assert seated_y + pose["drop_thighs"] * thigh == pytest.approx(stand_ankle[1], abs=1.0)
    hip, knee = parts["leg_upper_right"].pivot, _world(parts, turns, "leg_lower_right")
    assert knee[0] - hip[0] == pytest.approx(thigh, abs=2.0)  # the thigh is level, pointing forward
    assert knee[1] == pytest.approx(hip[1], abs=2.0)


def test_walk_is_a_cycle_of_eight_whose_second_half_swaps_the_sides():
    poses = poses_for_view("side")
    frames = [poses[f"walk_{index}"] for index in range(1, 9)]
    assert all(frame["flat_feet"] for frame in frames)
    for first, second in zip(frames[:4], frames[4:], strict=True):
        swapped = {
            part.replace("right", "@").replace("left", "right").replace("@", "left"): angle
            for part, angle in first["turns"].items()
        }
        assert second["turns"] == swapped
    for earlier, later in zip(frames, frames[1:] + frames[:1], strict=True):
        assert earlier != later


def test_flat_feet_keep_each_sole_level_in_the_drawing():
    parts = build_view_parts(load_spec(SPECS[0]), "side")
    pose = {"turns": {"leg_upper_right": -40, "leg_lower_right": 30}, "flat_feet": True}
    svg = compose(parts, pose)
    assert "rotate(10 " in svg  # the foot's own turn: minus the sum of the leg turns


@pytest.mark.parametrize("view", ["side", "back", "three_quarter"])
def test_exported_view_rig_draws_the_same_as_the_preview_and_carries_its_poses(view, tmp_path):
    spec = load_spec(SPECS[-1])
    folder = export_rig(spec, tmp_path, view)
    assert folder.name == f"{spec.id}-{view.replace('_', '-')}"
    parts = load_parts(folder)
    for name, pose in poses_for_view(view).items():
        drawn = compose(parts, pose, "neutral", folder.name)
        expected = figure_svg(spec, pose, "neutral", view)
        assert (
            expected.removeprefix(
                '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1536">'
            )
            .removesuffix("</svg>")
            .replace(f'id="{spec.id}"', f'id="{folder.name}"')
            == drawn
        ), name
    import tomllib

    written = tomllib.loads((folder / "poses.toml").read_text(encoding="utf-8"))
    assert set(written) == set(poses_for_view(view))


def test_a_pose_can_face_left_by_mirroring_the_whole_figure():
    parts = build_view_parts(load_spec(SPECS[0]), "side")
    assert 'transform="translate(1024 0) scale(-1 1)"' in compose(parts, {"facing": "left"})


# ---- Phase 3: props, held props and scenes ----

import re  # noqa: E402

from figgen.figure import THIGH_RADIUS, _turn_chain  # noqa: E402
from figgen.props import HELD, SCENE, chair, desk, held_prop, papers, placed  # noqa: E402
from figgen.scene import DESK_WIDTH, HAND_RADIUS, desk_scene, props_sheet_svg  # noqa: E402


def _net_turn(chain: str) -> float:
    return sum(float(angle) for angle in re.findall(r"rotate\((-?[\d.]+) ", chain))


@pytest.mark.parametrize("name", sorted(HELD))
def test_every_held_prop_is_well_formed_and_has_a_grip_and_is_deterministic(name):
    prop = held_prop(name)
    ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{prop.svg}</svg>')
    assert "grip" in prop.anchors
    assert prop.svg == held_prop(name).svg


def test_scene_props_are_well_formed_and_carry_their_anchors():
    for prop, anchor in ((papers(), "base"), (desk(300), "surface_left"), (chair(210), "seat")):
        ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{placed(prop, (5, 5))}</svg>')
        assert anchor in prop.anchors
    assert set(SCENE) == {"papers", "desk", "chair"}
    ET.fromstring(props_sheet_svg())


def test_a_held_prop_is_a_part_of_the_forearm_and_other_rigs_carry_none():
    spec = load_spec(SPECS[0])
    held = build_view_parts(spec, "side", ("lantern@right",))
    assert held["prop_lantern_right"].parent == "forearm_right"
    assert held["prop_lantern_right"].level
    assert not any(name.startswith("prop_") for name in build_view_parts(spec, "side"))


def test_a_level_prop_hangs_upright_and_an_ordinary_prop_follows_the_arm():
    parts = build_view_parts(load_spec(SPECS[0]), "side", ("lantern@right", "magnifier@left"))
    turns = {"arm_right": -70.0, "forearm_right": -55.0, "arm_left": 30.0, "forearm_left": 20.0}
    assert _net_turn(_turn_chain(parts, "prop_lantern_right", turns)) == pytest.approx(0.0)
    assert _net_turn(_turn_chain(parts, "prop_magnifier_left", turns)) == pytest.approx(50.0)


def test_the_prop_sits_in_the_palm_a_fixed_distance_from_the_wrist():
    parts = build_view_parts(load_spec(SPECS[0]), "side", ("lantern@right",))
    wrist = parts["hand_right_open"].pivot
    assert math.dist(wrist, parts["prop_lantern_right"].pivot) == pytest.approx(20.0)
    pose = {"turns": {"arm_right": -70.0, "forearm_right": -55.0}}
    ET.fromstring(f'<svg xmlns="http://www.w3.org/2000/svg">{compose(parts, pose)}</svg>')


@pytest.mark.parametrize(
    ("held", "message"),
    [
        (("torch@right",), "unknown held prop"),
        (("lantern",), "name@right or name@left"),
        (("lantern@middle",), "name@right or name@left"),
        (("lantern@right", "key@right"), "already holds"),
    ],
)
def test_bad_held_props_are_refused(held, message):
    with pytest.raises((KeyError, ValueError), match=message):
        build_view_parts(load_spec(SPECS[0]), "side", held)


def test_exported_rig_with_a_held_prop_keeps_level_and_lists_the_file(tmp_path):
    import tomllib

    spec = load_spec(SPECS[-1])
    folder = export_rig(spec, tmp_path, "side", ("lantern@right",))
    assert "level = true" in (folder / "rig.toml").read_text(encoding="utf-8")
    parts = load_parts(folder)
    assert parts["prop_lantern_right"].level
    licences = tomllib.loads((folder / "LICENCES.toml").read_text(encoding="utf-8"))
    assert "prop_lantern_right.svg" in {entry["file"] for entry in licences["asset"]}
    pose = poses_for_view("side")["reach"]
    assert compose(parts, pose, "neutral", folder.name).replace(folder.name, "x") == compose(
        build_view_parts(spec, "side", ("lantern@right",)), pose, "neutral", "x"
    )


@pytest.mark.parametrize("height_heads", [6.0, 7.0, 8.0])
def test_the_scene_puts_the_chair_under_the_hips_and_the_desk_under_the_hands(height_heads):
    data = {**_raw(), "height_heads": height_heads}
    svg, measures = desk_scene(parse_spec(data))
    ET.fromstring(svg)
    assert measures["seat_y"] == pytest.approx(measures["hip_y"] + THIGH_RADIUS)
    assert measures["desk_top"] == pytest.approx(measures["wrist_y"] + HAND_RADIUS)
    # the thighs fit under the desk slab (26 thick) and the desk ends beyond the hands
    assert measures["desk_top"] + 26 < measures["hip_y"] - THIGH_RADIUS
    assert measures["desk_left"] + DESK_WIDTH > measures["desk_left"]
    assert measures["seat_y"] < 1400  # the seat is above the floor line
