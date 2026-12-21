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
    layout = layout_for(load_spec(SPECS[0]))
    assert layout.top_y == pytest.approx(1400 - 7 * 150)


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
