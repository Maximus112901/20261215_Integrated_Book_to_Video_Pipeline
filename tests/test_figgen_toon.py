"""figgen Phase 6: a spec as a toon2d archetype (no skia needed)."""

from pathlib import Path

import pytest
from figgen.spec import load_spec
from figgen.toon import PREFIX, WIDTH_RANGE, archetype, archetype_name

SPEC_DIR = Path(__file__).resolve().parents[1] / "scripts" / "figgen" / "specs"
SPECS = sorted(SPEC_DIR.glob("*.toml"))
# The keys toon2d's own archetypes use, plus the ones the cast hooks read.
ENGINE_KEYS = {
    "torso",
    "accent",
    "pants",
    "shoes",
    "hat",
    "prop",
    "hair",
    "width",
    "skin",
    "skin_shade",
}
HOOK_KEYS = {"hair_colour", "torso_shade", "hands", "bag_colour", "overlay"}


@pytest.mark.parametrize("spec_path", SPECS, ids=lambda path: path.stem)
def test_every_spec_makes_an_archetype_with_only_known_keys(spec_path):
    design = archetype(load_spec(spec_path))
    assert set(design) >= ENGINE_KEYS
    assert set(design) <= ENGINE_KEYS | HOOK_KEYS | {
        "parts",
        "coat",
        "robe",
        "glasses",
        "moustache",
    }
    assert WIDTH_RANGE[0] <= design["width"] <= WIDTH_RANGE[1]
    assert all(isinstance(part, str) for part in design["parts"])


def test_the_detective_keeps_her_palette_and_features():
    spec = load_spec(SPEC_DIR / "auburn-curls-gen.toml")
    design = archetype(spec)
    assert archetype_name(spec) == PREFIX + "auburn-curls-gen"
    assert design["hair"] == "fg_curly_long"
    assert design["hair_colour"] == spec.palette["hair"]
    assert (design["torso"], design["pants"]) == (spec.palette["top"], spec.palette["bottom"])
    assert design["coat"] is True
    assert design["glasses"] is True
    assert design["hands"] == spec.palette["gloves"]  # gloves colour the hands
    assert design["overlay"] == ["fg_bag"] and design["bag_colour"] == spec.palette["bag"]
    assert "moustache" not in design


def test_bald_has_no_hair_and_a_dress_is_a_robe():
    bald = archetype(load_spec(SPEC_DIR / "suspect-bald-sweater.toml"))
    assert bald["hair"] is None and bald["moustache"] is True
    dress = archetype(load_spec(SPEC_DIR / "suspect-bun-dress.toml"))
    assert dress["robe"] is True and "coat" not in dress and dress["hair"] == "fg_bun"


def test_every_hair_and_part_name_is_one_the_engine_cast_draws():
    # figgen_cast.py registers these names; keep the two lists in step.
    cast = (
        SPEC_DIR.parents[2] / "video/scripts/spikes/toon2d/engine/toon2d/figgen_cast.py"
    ).read_text(encoding="utf-8")
    for spec_path in SPECS:
        design = archetype(load_spec(spec_path))
        names = [design["hair"]] if design["hair"] else []
        names += [part for part in design["parts"] if part.startswith("fg_")]
        names += design.get("overlay", [])
        for name in names:
            assert f"'{name}'" in cast, name


def test_grid_rects_never_overlap_and_fit_the_sheet():
    from figgen.toon import grid_rects

    rects, (width, height) = grid_rects(18, (340, 440))
    assert len(rects) == 18
    for left, upper, rect_w, rect_h in rects:
        assert left + rect_w <= width and upper + rect_h <= height
    for i, a in enumerate(rects):
        for b in rects[i + 1 :]:
            assert (
                a[0] + a[2] <= b[0]
                or b[0] + b[2] <= a[0]
                or a[1] + a[3] <= b[1]
                or b[1] + b[3] <= a[1]
            )


def _frames(names):
    return [
        {
            "name": name,
            "pose": name.split("_")[0],
            "expression": "neutral",
            "anchors": {"head": [10, 10]},
        }
        for name in names
    ]


def test_a_toon_atlas_manifest_passes_the_strict_loader_and_names_its_walk():
    from figgen.atlas import load_manifest
    from figgen.toon import atlas_manifest

    names = ["stand", "walk_1", "walk_2"]
    manifest = atlas_manifest(
        "fg-x", "fg-x-atlas.png", (340, 440), (170, 416), 0.6, _frames(names), {"walk": names[1:]}
    )
    assert load_manifest(manifest)["animations"]["walk"]["frames"] == ["walk_1", "walk_2"]
    assert manifest["frames"]["stand"]["ground"] == [170, 416]


def test_a_toon_atlas_manifest_naming_a_missing_frame_is_refused():
    from figgen.atlas import AtlasError
    from figgen.toon import atlas_manifest

    with pytest.raises(AtlasError, match="missing frames"):
        atlas_manifest(
            "fg-x", "x.png", (340, 440), (170, 416), 0.6, _frames(["stand"]), {"walk": ["walk_1"]}
        )
