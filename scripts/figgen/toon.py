"""A figgen spec as a toon2d archetype (ADR 0013, Phase 6).

toon2d draws its own big-headed, ink-outlined people from an archetype dict (colours, a hair name,
costume part names, a width). This turns one character spec into that dict, so the same TOML makes
the rig for the kit-style pipeline and the cast member for toon2d scenes. No skia here: the drawing
of the new hair, costume parts and bag lives with the engine (figgen_cast.py there); this module
only names them, so it can be tested without the engine.
"""

from .spec import Spec

PREFIX = "fg-"  # an archetype made from a spec is `fg-<spec id>`
HAIR_PREFIX = "fg_"
WIDTH_RANGE = (0.9, 1.22)  # toon2d's own archetypes run from 0.92 to 1.22
WIDTH_PER_SHOULDER_HEADS = 1.4  # a spec's shoulder_heads of 1.4 is a normal width

PARTS = {
    "jacket": ["collar", "center_buttons"],
    "sweater": ["fg_crewneck"],
    "coat": ["fg_coat"],
    "dress": ["fg_dress"],
}


def archetype_name(spec: Spec) -> str:
    return PREFIX + spec.id


def archetype(spec: Spec) -> dict:
    """The archetype dict for `toon2d.character.make`. Keys the engine already reads keep their
    meaning; `hair_colour`, `torso_shade`, `hands`, `bag_colour` and `overlay` are read by the
    cast hooks."""
    palette = spec.palette
    low, high = WIDTH_RANGE
    width = min(high, max(low, spec.shoulder_heads / WIDTH_PER_SHOULDER_HEADS))
    design = {
        "torso": palette["top"],
        "torso_shade": palette["top_shade"],
        "accent": palette["shirt"],
        "pants": palette["bottom"],
        "shoes": palette["shoes"],
        "skin": palette["skin"],
        "skin_shade": palette["skin_shade"],
        "hat": None,
        "prop": None,
        "hair": None if spec.hair_style == "bald" else HAIR_PREFIX + spec.hair_style,
        "hair_colour": palette["hair"],
        "parts": list(PARTS[spec.outfit]),
        "width": width,
    }
    if spec.outfit == "coat":
        design["coat"] = True  # the engine's long hem, to the knee
    if spec.outfit == "dress":
        design["robe"] = True  # the engine's wide, long skirt
    if "glasses" in spec.features:
        design["glasses"] = True
    if "moustache" in spec.features:
        design["moustache"] = True
    if "gloves" in spec.features:
        design["hands"] = palette["gloves"]
    if "bag" in spec.features:
        design["overlay"] = ["fg_bag"]
        design["bag_colour"] = palette["bag"]
    return design
