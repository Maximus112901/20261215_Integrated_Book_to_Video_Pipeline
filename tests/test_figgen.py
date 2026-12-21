"""figgen (ADR 0013): spec validation, determinism, joint geometry and a render smoke test."""

import math
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from figgen.figure import EXPRESSIONS, figure_svg
from figgen.sheet import load_poses, sheet_svg
from figgen.skeleton import layout_for, solve
from figgen.spec import SpecError, load_spec, parse_spec

SPEC_DIR = Path(__file__).resolve().parents[1] / "scripts" / "figgen" / "specs"
SPECS = sorted(SPEC_DIR.glob("*.toml"))


def _raw() -> dict:
    import tomllib

    return tomllib.loads(SPECS[0].read_text(encoding="utf-8"))


@pytest.mark.parametrize("spec_path", SPECS, ids=lambda path: path.stem)
def test_every_pose_and_expression_is_well_formed_svg(spec_path):
    spec = load_spec(spec_path)
    for turns in load_poses().values():
        ET.fromstring(figure_svg(spec, turns))
    for expression in EXPRESSIONS:
        ET.fromstring(figure_svg(spec, {}, expression))
    ET.fromstring(sheet_svg(spec, load_poses()))


def test_same_spec_gives_identical_bytes():
    spec = load_spec(SPECS[-1])  # the curly one draws from the seed
    assert figure_svg(spec, {}) == figure_svg(spec, {})


def test_seed_changes_curly_hair():
    data = {**_raw(), "hair_style": "curly", "seed": 1}
    other = {**data, "seed": 2}
    assert figure_svg(parse_spec(data), {}) != figure_svg(parse_spec(other), {})


def test_arm_bones_keep_their_length_in_every_pose():
    spec = load_spec(SPECS[0])
    layout = layout_for(spec)
    for turns in load_poses().values():
        joints = solve(layout, turns)
        for side in ("right", "left"):
            upper = math.dist(joints.shoulder[side], joints.elbow[side])
            fore = math.dist(joints.elbow[side], joints.wrist[side])
            assert upper == pytest.approx(layout.upper_arm)
            assert fore == pytest.approx(layout.forearm)


def test_stand_lowers_the_arms_and_wave_raises_the_right_one():
    layout = layout_for(load_spec(SPECS[0]))
    poses = load_poses()
    standing = solve(layout, poses["stand"])
    assert standing.wrist["right"][1] > standing.shoulder["right"][1] + 300
    waving = solve(layout, poses["wave"])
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

    png = svg_to_png(figure_svg(load_spec(SPECS[0]), {}), 256)
    assert png.startswith(b"\x89PNG")
