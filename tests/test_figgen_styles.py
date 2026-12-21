"""figgen Phase 5: hair styles, outfits, features and the bundled character specs (ADR 0013)."""

import tomllib
import xml.etree.ElementTree as ET
from pathlib import Path

import pytest
from figgen.figure import build_pose_turns, figure_svg
from figgen.rigfile import export_rig
from figgen.spec import FEATURES, HAIR_STYLES, OUTFITS, SpecError, load_spec, parse_spec
from figgen.views import VIEWS, build_view_parts
from figgen.vocab import load_poses, poses_for_view

SPEC_DIR = Path(__file__).resolve().parents[1] / "scripts" / "figgen" / "specs"


def _raw() -> dict:
    return tomllib.loads((SPEC_DIR / "auburn-curls-gen.toml").read_text(encoding="utf-8"))


def _with(**change) -> dict:
    data = _raw()
    data.update(change)
    return data


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("outfit", sorted(OUTFITS))
@pytest.mark.parametrize("hair", sorted(HAIR_STYLES))
def test_every_hair_style_and_outfit_draws_in_every_view(hair, outfit, view):
    spec = parse_spec(_with(hair_style=hair, outfit=outfit))
    ET.fromstring(figure_svg(spec, poses_for_view(view)["stand"], "neutral", view))


@pytest.mark.parametrize("feature", sorted(FEATURES))
@pytest.mark.parametrize("view", VIEWS)
def test_every_feature_draws_in_every_view(feature, view):
    data = _with(features=[feature])
    spec = parse_spec(data)
    ET.fromstring(figure_svg(spec, None, "neutral", view))


def test_figures_are_deterministic_for_the_new_styles():
    spec = parse_spec(_raw())
    assert figure_svg(spec, None, "neutral", "side") == figure_svg(spec, None, "neutral", "side")


def test_the_new_styles_change_the_picture():
    base = figure_svg(parse_spec(_with(hair_style="short", outfit="jacket", features=[])))
    for change in ({"hair_style": "bun"}, {"hair_style": "bald"}, {"outfit": "coat"}):
        assert figure_svg(parse_spec(_with(**{"features": [], **change}))) != base


def test_a_coat_or_dress_has_a_skirt_that_swings_with_the_legs_and_other_outfits_do_not():
    sitting = load_poses()["sit"] if "sit" in load_poses() else poses_for_view("side")["sit"]
    for outfit in ("coat", "dress"):
        parts = build_view_parts(parse_spec(_with(outfit=outfit)), "side")
        assert "skirt" in parts
        turns = build_pose_turns(parts, sitting)
        assert -80.0 <= turns["skirt"] < -60.0  # lies along the thighs
    for outfit in ("jacket", "sweater"):
        assert "skirt" not in build_view_parts(parse_spec(_with(outfit=outfit)), "side")


def test_a_standing_skirt_hangs_straight():
    parts = build_view_parts(parse_spec(_raw()), "side")
    assert build_pose_turns(parts, poses_for_view("side")["stand"]).get("skirt", 0.0) == 0.0


@pytest.mark.parametrize(
    ("change", "message"),
    [
        ({"hair_style": "mohawk"}, "hair_style"),
        ({"outfit": "armour"}, "outfit"),
        ({"features": ["wings"]}, "feature"),
    ],
)
def test_unknown_styles_are_rejected(change, message):
    with pytest.raises(SpecError, match=message):
        parse_spec(_with(**change))


@pytest.mark.parametrize("feature", ["gloves", "bag"])
def test_a_feature_that_needs_a_colour_is_refused_without_it(feature):
    data = _with(features=[feature])
    del data["palette"][feature]
    with pytest.raises(SpecError, match=feature):
        parse_spec(data)


def test_an_unknown_palette_key_is_still_refused():
    data = _raw()
    data["palette"]["sparkle"] = "#ffffff"
    with pytest.raises(SpecError, match="palette keys"):
        parse_spec(data)


def test_gloves_and_frames_colour_the_hands_and_glasses():
    spec = parse_spec(_raw())
    assert spec.hand_colour == "#7a0c14"
    assert spec.frames_colour == "#5c0f1e"
    plain = parse_spec(_with(features=["glasses"]))
    assert plain.hand_colour == plain.palette["skin"]
    assert "#7a0c14" in figure_svg(spec)
    assert "#7a0c14" not in figure_svg(plain)


@pytest.mark.parametrize("spec_path", sorted(SPEC_DIR.glob("*.toml")), ids=lambda path: path.stem)
def test_every_bundled_spec_exports_a_rig_that_the_video_gate_still_refuses_unsigned(
    spec_path, tmp_path
):
    spec = load_spec(spec_path)
    folder = export_rig(spec, tmp_path / spec.id)
    licences = (folder / "LICENCES.toml").read_text(encoding="utf-8")
    assert "claude-drawn" in licences
    records = tomllib.loads(licences)["asset"]
    assert not any("likeness" in record for record in records)  # only the owner adds one


def test_the_detective_spec_is_the_traced_colours_in_a_coat():
    spec = load_spec(SPEC_DIR / "auburn-curls-gen.toml")
    assert (spec.hair_style, spec.outfit) == ("curly_long", "coat")
    assert set(spec.features) == {"glasses", "gloves", "bag"}


def test_install_refuses_an_existing_rig_folder(monkeypatch, tmp_path):
    import build_figures

    monkeypatch.setattr(build_figures, "RIG_DIR", tmp_path)
    spec_path = SPEC_DIR / "auburn-curls-gen.toml"
    assert build_figures.refused_installs([spec_path], ["front", "side"]) == []
    (tmp_path / "auburn-curls-gen-side").mkdir()
    assert build_figures.refused_installs([spec_path], ["front", "side"]) == [
        "auburn-curls-gen-side"
    ]
