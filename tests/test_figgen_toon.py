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
