"""A character spec: proportions, palette, hair, outfit and features, read from TOML.

The spec is untrusted input like any other file: it is validated strictly and an unknown or
missing key is an error, never a silent default.
"""

import tomllib
from dataclasses import dataclass
from pathlib import Path

HAIR_STYLES = {"short", "curly", "curly_long", "long", "bun", "bald"}
OUTFITS = {"jacket", "sweater", "coat", "dress"}
FEATURES = {"moustache", "glasses", "gloves", "bag"}
PALETTE_KEYS = {"skin", "skin_shade", "hair", "top", "top_shade", "shirt", "bottom", "shoes", "ink"}
# Optional colours: the glove and bag features need theirs; frames default to the ink colour.
OPTIONAL_PALETTE = {"gloves", "bag", "frames"}
FEATURE_COLOURS = {"gloves": "gloves", "bag": "bag"}
NUMBER_KEYS = {"height_heads", "shoulder_heads", "hip_heads", "seed"}
TEXT_KEYS = {"id", "hair_style", "outfit"}
# Optional layout fractions of the figure's height (top of head to soles); see skeleton.DEFAULTS.
PROPORTION_KEYS = ("head", "shoulder", "hip", "knee", "hem", "skirt")
TOP_KEYS = NUMBER_KEYS | TEXT_KEYS | {"features", "palette", "proportions"}


class SpecError(ValueError):
    """The spec file is not a valid character spec."""


@dataclass(frozen=True)
class Spec:
    id: str
    height_heads: float
    shoulder_heads: float
    hip_heads: float
    hair_style: str
    outfit: str
    features: frozenset[str]
    palette: dict[str, str]
    seed: int
    proportions: dict[str, float]

    @property
    def frames_colour(self) -> str:
        return self.palette.get("frames", self.palette["ink"])

    @property
    def hand_colour(self) -> str:
        return self.palette["gloves"] if "gloves" in self.features else self.palette["skin"]


def _check_colour(key: str, value: object) -> str:
    is_hex = isinstance(value, str) and len(value) == 7 and value.startswith("#")
    if not is_hex or any(char not in "0123456789abcdefABCDEF" for char in value[1:]):
        raise SpecError(f"palette.{key} must be a #RRGGBB colour, got {value!r}")
    return value


def _check_proportions(table: object) -> dict[str, float]:
    if not isinstance(table, dict) or set(table) - set(PROPORTION_KEYS):
        raise SpecError(f"proportions must be a table with keys from {list(PROPORTION_KEYS)}")
    for key, value in table.items():
        if isinstance(value, bool) or not isinstance(value, int | float) or not 0.05 <= value <= 1:
            raise SpecError(f"proportions.{key} must be a fraction of the height, 0.05 to 1")
    return {key: float(value) for key, value in table.items()}


def parse_spec(data: dict) -> Spec:
    unknown = set(data) - TOP_KEYS
    if unknown:
        raise SpecError(f"unknown spec keys: {sorted(unknown)}")
    missing = (TOP_KEYS - {"features", "proportions"}) - set(data)
    if missing:
        raise SpecError(f"missing spec keys: {sorted(missing)}")
    for key in NUMBER_KEYS:
        if isinstance(data[key], bool) or not isinstance(data[key], int | float):
            raise SpecError(f"{key} must be a number")
    if not 5.0 <= data["height_heads"] <= 9.0:
        raise SpecError("height_heads must be between 5 and 9")
    if not 1.0 <= data["shoulder_heads"] <= 3.0 or not 0.6 <= data["hip_heads"] <= 2.5:
        raise SpecError("shoulder_heads must be 1 to 3 and hip_heads 0.6 to 2.5")
    if data["hair_style"] not in HAIR_STYLES:
        raise SpecError(f"hair_style must be one of {sorted(HAIR_STYLES)}")
    if data["outfit"] not in OUTFITS:
        raise SpecError(f"outfit must be one of {sorted(OUTFITS)}")
    features = set(data.get("features", []))
    if features - FEATURES:
        raise SpecError(f"unknown features: {sorted(features - FEATURES)}")
    proportions = _check_proportions(data.get("proportions", {}))
    palette = data["palette"]
    if not PALETTE_KEYS <= set(palette) <= PALETTE_KEYS | OPTIONAL_PALETTE:
        raise SpecError(
            f"palette keys must be {sorted(PALETTE_KEYS)} plus any of {sorted(OPTIONAL_PALETTE)}"
        )
    for feature, colour in FEATURE_COLOURS.items():
        if feature in features and colour not in palette:
            raise SpecError(f"the {feature} feature needs palette.{colour}")
    return Spec(
        id=str(data["id"]),
        height_heads=float(data["height_heads"]),
        shoulder_heads=float(data["shoulder_heads"]),
        hip_heads=float(data["hip_heads"]),
        hair_style=data["hair_style"],
        outfit=data["outfit"],
        features=frozenset(features),
        palette={key: _check_colour(key, value) for key, value in palette.items()},
        seed=int(data["seed"]),
        proportions=proportions,
    )


def load_spec(path: Path) -> Spec:
    return parse_spec(tomllib.loads(path.read_text(encoding="utf-8")))
