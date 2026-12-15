"""A character's or companion's rig: its art cut into parts for the video project (ADR 0036).

A companion dog's rig (ADR 0042) is the same folder with `kind = "dog"`: its own part names, its own
poses.toml and no expressions. It records the master it was cut from.

The folder is assets/rigs/<character id>/. It holds rig.toml (name, viewbox, and per part a pivot,
a parent, a z order and a swap group), one SVG per part, character_full.svg, LICENCES.toml and
reference/. The video pack names these files; the app never draws with them. Loading is one gate:
the character passes its own gate, every file has a licence entry that allows commercial and video
use, the full figure carries the owner's likeness record, and the full figure's paths are exactly
the paths of the rest-pose parts. Like the other gates it proves that a record exists, not that it
is true. Nothing is repaired.
"""

import hashlib
import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from puzzlebook.core.pdf import FONT_DIR
from puzzlebook.design.character import load_character
from puzzlebook.design.design_folder import (
    LICENCES_FILE,
    MODEL_TRACED,
    AssetEntry,
    DesignError,
    check_parts,
    check_svg,
    read_toml,
    read_view_box,
)
from puzzlebook.design.flat_style import FlatStyleError, check_flat_art
from puzzlebook.design.pose import (
    NUMBER,
    Piece,
    check_choices,
    check_tree,
    load_dog_poses,
    load_expressions,
    load_poses,
    map_path,
)

RIGS_DIR = FONT_DIR.parent / "rigs"
SHOWN_RIGS_DIR = "puzzlebook/assets/rigs"  # the project-root path that the pack shows
RIG_FILE = "rig.toml"
FULL_ART = "character_full.svg"
CLAUDE_DRAWN = "claude-drawn"
REQUIRED_PARTS = (
    "torso",
    "head",
    "arm_left",
    "arm_right",
    "forearm_left",
    "forearm_right",
    "eyes_open",
    "eyes_closed",
    "mouth_closed",
    "mouth_open",
    "mouth_wide",
)
# Alternatives of one feature. Exactly one of each group is drawn in the rest pose.
SWAP_GROUPS = {
    "eyes": ("eyes_open", "eyes_closed"),
    "mouth": ("mouth_closed", "mouth_open", "mouth_wide"),
}
# A posable rig (ADR 0040) has every state below, so that every pose and expression works on it.
POSABLE_SWAPS = {
    "eyes": (*SWAP_GROUPS["eyes"], "eyes_wide", "eyes_narrow"),
    "mouth": (*SWAP_GROUPS["mouth"], "mouth_smile", "mouth_frown", "mouth_sneer", "mouth_side"),
    "brows": ("brows_neutral", "brows_raised", "brows_angry", "brows_sad", "brows_skew"),
    "hand_left": ("hand_left_open", "hand_left_fist", "hand_left_point"),
    "hand_right": ("hand_right_open", "hand_right_fist", "hand_right_point"),
}
LIMB_PARTS = tuple(
    f"{part}_{side}" for part in ("leg_upper", "leg_lower", "foot") for side in ("left", "right")
)
POSABLE_PARTS = tuple(
    dict.fromkeys(
        [name for group in POSABLE_SWAPS.values() for name in group if name not in REQUIRED_PARTS]
        + list(LIMB_PARTS)
    )
)
OPTIONAL_PARTS = ("legs", "hair_back", "glasses", *POSABLE_PARTS)
DOG = "dog"
DOG_SWAPS = {
    "eyes": ("eyes_open", "eyes_closed"),
    "hind_far": ("leg_back_far", "haunch_far"),
    "hind_near": ("leg_back_near", "haunch_near"),
}
DOG_PARTS = (
    "body",
    "head",
    "tail",
    "leg_front_far",
    "leg_front_near",
    *(name for group in DOG_SWAPS.values() for name in group),
)
DOG_OPTIONAL_PARTS = ("collar",)
_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
# Absolute commands only, so that a part's geometry never depends on the path before it.
_PATH_DATA = re.compile(r"[MLCQZHV0-9eE+\-.,\s]*")
_NUMBER = re.compile(NUMBER)
_BACKGROUND_SHARE = 0.98  # a path this wide and this tall is a background, not a part


class PartSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    pivot: tuple[float, float]
    parent: str | None = None  # TOML has no null: a part with no parent is the root
    z: int
    swap: str | None = None
    rest: bool = True


class RigSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    name: str = Field(min_length=1)
    # "pack" when the story pack names the character, "owner" when the owner gave the name.
    name_source: Literal["pack", "owner"]
    viewbox: tuple[float, float, float, float]
    # The rig's own colours, for a figure that is no series character (ADR 0040).
    palette: list[str] | None = None
    kind: Literal["person", "dog"] = "person"
    # A dog rig names the companion master.svg it was cut from (ADR 0042).
    master_sha256: str | None = None
    parts: dict[str, PartSpec]


def is_posable(names) -> bool:
    return any(name in POSABLE_PARTS for name in names)


def posable_problems(parts: dict[str, str | None]) -> list[str]:
    """`parts` maps each part to its swap group. Empty for a rig with no posable part."""
    if not is_posable(parts):
        return []
    problems = [f"a posable rig needs {name}" for name in LIMB_PARTS if name not in parts]
    return problems + swap_group_problems(parts, POSABLE_SWAPS)


def swap_group_problems(parts: dict[str, str | None], groups: dict) -> list[str]:
    """Each group of `groups` must hold exactly its parts."""
    return [
        f"swap group {group} must hold {', '.join(expected)}"
        for group, expected in groups.items()
        if {name for name, swap in parts.items() if swap == group} != set(expected)
    ]


class RigAssetEntry(AssetEntry):
    """A LICENCES.toml entry of a rig: the common entry plus the two video keys (ADR 0036)."""

    video_use: bool
    video_use_basis: str = Field(min_length=1)  # the licence text and access date it rests on
    likeness_of: str | None = None  # every file but the full figure points at the full figure


@dataclass(frozen=True)
class DrawnPath:
    d: str  # whitespace normalised
    fill: str
    fill_rule: str | None


@dataclass(frozen=True)
class Rig:
    spec: RigSpec
    folder: Path
    files: dict[str, bytes]  # file name -> bytes, the full figure and the parts
    licences: tuple[str, ...]
    drawn: dict[str, tuple[tuple[str, str], ...]]  # part -> its (d, fill) paths

    def pieces(self) -> dict[str, Piece]:
        return {
            name: Piece(part.pivot, part.parent, part.z, part.swap, part.rest, self.drawn[name])
            for name, part in self.spec.parts.items()
        }


def part_file(part: str) -> str:
    return f"{part}.svg"


def sorted_parts(spec: RigSpec) -> list[str]:
    """Part names by z, then by name: the order of the pack and the order of the full figure."""
    return sorted(spec.parts, key=lambda name: (spec.parts[name].z, name))


def _numbers(text: str) -> list[float]:
    return [float(match) for match in _NUMBER.findall(text)]


def read_paths(
    svg: str, file_name: str, palette: list[str], view_box: tuple[float, ...]
) -> list[DrawnPath]:
    """The paths of a rig SVG in drawing order. Only <svg>, <g> and <path> may appear, with no
    transform, so the geometry is in `d` and two files can be compared path by path."""
    root = ElementTree.fromstring(svg)
    if read_view_box(root, file_name) != view_box:
        raise DesignError(f"{file_name}: its viewBox is not the rig's viewbox {list(view_box)}")
    allowed = {colour.upper() for colour in palette}
    found: list[DrawnPath] = []

    def walk(element: ElementTree.Element, fill: str | None) -> None:
        name = element.tag.rpartition("}")[2]
        if name not in ("svg", "g", "path"):
            raise DesignError(f"{file_name}: a rig part may hold only <path> shapes, not <{name}>")
        if "transform" in element.attrib:
            raise DesignError(f"{file_name}: a rig part may not use transform; bake it into d")
        fill = element.attrib.get("fill", fill)
        if name == "path":
            data = " ".join(element.attrib.get("d", "").split())
            if not data or not _PATH_DATA.fullmatch(data):
                raise DesignError(f"{file_name}: a path needs absolute commands in d")
            if fill is None or fill.upper() not in allowed:
                raise DesignError(f"{file_name}: path fill {fill!r} is not a colour anchor")
            _refuse_background(data, file_name, view_box)
            found.append(DrawnPath(data, fill.upper(), element.attrib.get("fill-rule")))
        for child in element:
            walk(child, fill)

    walk(root, None)
    return found


def _refuse_background(data: str, file_name: str, view_box: tuple[float, ...]) -> None:
    numbers = _numbers(data)
    xs, ys = numbers[0::2], numbers[1::2]
    if not xs or not ys:
        return
    _, _, width, height = view_box
    if (max(xs) - min(xs)) >= _BACKGROUND_SHARE * width and (
        max(ys) - min(ys)
    ) >= _BACKGROUND_SHARE * height:
        raise DesignError(f"{file_name}: a path covers the whole viewBox, which is a background")


def _read_entries(folder: Path) -> tuple[list[RigAssetEntry], bytes]:
    path = folder / LICENCES_FILE
    data, raw = read_toml(path)
    assets = data.get("asset", [])
    if not isinstance(assets, list):
        raise DesignError(f"{path}: asset must be a list of [[asset]] tables")
    try:
        return [RigAssetEntry.model_validate(item) for item in assets], raw
    except ValidationError as error:
        raise DesignError(f"{path}: {error}") from error


def _check_entry(rig_id: str, entry: RigAssetEntry, owner_signed: bool, subject: str) -> None:
    """Checks 3 (licence side) and 4: commercial and video use, and the likeness record."""
    name = entry.file
    if entry.licence not in (MODEL_TRACED, CLAUDE_DRAWN):
        raise DesignError(f"Rig art {name!r} needs licence {MODEL_TRACED!r} or {CLAUDE_DRAWN!r}")
    if not entry.commercial_use:
        raise DesignError(f"Rig art {name!r} has commercial_use = false")
    if not entry.video_use:
        raise DesignError(
            f"Rig art {name!r} has video_use = false ({entry.video_use_basis}); "
            "the export stops until the owner decides"
        )
    for part in entry.part:
        if part.scope != "object" or getattr(part, subject) != rig_id:
            raise DesignError(f'Rig art {name!r}: part {part.name!r} needs {subject} = "{rig_id}"')
    if name == FULL_ART:
        if owner_signed and (entry.likeness is None or entry.likeness.checked_by != "owner"):
            raise DesignError(
                f"Rig art {name!r} needs an [asset.likeness] record that the owner has signed "
                "(ADR 0029, ADR 0036). An agent never writes it."
            )
        if entry.licence != MODEL_TRACED:
            raise DesignError(f"Rig art {name!r} is the traced figure: licence {MODEL_TRACED!r}")
    elif entry.likeness_of != FULL_ART:
        raise DesignError(f'Rig art {name!r} needs likeness_of = "{FULL_ART}"')


def load_rig(
    rig_id: str,
    rigs_dir: Path | None = None,
    palette: list[str] | None = None,
    owner_signed: bool = True,
) -> Rig:
    """The rig folder through its gate, or DesignError. `palette` is the character's colour
    anchors; without it the character's own gate runs and supplies them. Only a review tool
    passes `owner_signed=False`, to draw the sheets that the owner signs from."""
    if not _ID.fullmatch(rig_id):
        raise DesignError(f"Not a character id: {rig_id!r}")
    folder = (rigs_dir or RIGS_DIR) / rig_id
    data, spec_bytes = read_toml(folder / RIG_FILE)
    try:
        spec = RigSpec.model_validate(data)
    except ValidationError as error:
        raise DesignError(f"{folder / RIG_FILE}: {error}") from error
    if spec.id != rig_id:
        raise DesignError(f"{folder / RIG_FILE}: id {spec.id!r} does not match {rig_id!r}")
    if palette is None:
        palette = spec.palette
    if palette is None and spec.kind == DOG:
        raise DesignError(f"{folder / RIG_FILE}: a dog rig needs its palette")
    if palette is None:
        palette = list(load_character(rig_id).spec.colour_anchors.values())

    dog = spec.kind == DOG
    required = DOG_PARTS if dog else REQUIRED_PARTS
    optional = DOG_OPTIONAL_PARTS if dog else OPTIONAL_PARTS
    missing = [name for name in required if name not in spec.parts]
    unknown = sorted(set(spec.parts) - set(required) - set(optional))
    if missing or unknown:
        raise DesignError(
            f"{folder / RIG_FILE}: missing parts {missing or 'none'}, unknown parts "
            f"{unknown or 'none'}"
        )
    swaps = {name: part.swap for name, part in spec.parts.items()}
    problems = swap_group_problems(swaps, DOG_SWAPS) if dog else posable_problems(swaps)
    if dog and not spec.master_sha256:
        problems.append("a dog rig needs master_sha256, of the master it was cut from")
    if problems:
        raise DesignError(f"{folder / RIG_FILE}: " + "; ".join(problems))
    check_tree(spec.parts)
    names = {part_file(name) for name in spec.parts} | {FULL_ART}
    present = {file.name for file in folder.glob("*.svg")}
    if present != names:
        raise DesignError(
            f"{folder}: svg files differ from the parts. Missing {sorted(names - present)}, "
            f"extra {sorted(present - names)}"
        )

    entries, licence_bytes = _read_entries(folder)
    listed = {entry.file for entry in entries}
    if listed != names:
        raise DesignError(
            f"{folder / LICENCES_FILE}: entries differ from the files. Missing "
            f"{sorted(names - listed)}, extra {sorted(listed - names)}"
        )
    view_box = tuple(spec.viewbox)
    drawn: dict[str, list[DrawnPath]] = {}
    files: dict[str, bytes] = {}
    licences = []
    for entry in sorted(entries, key=lambda item: item.file):
        _check_entry(rig_id, entry, owner_signed, "companion" if dog else "character")
        check_parts(folder, entry)  # the model gate: allowed model licence, reference file
        raw = (folder / entry.file).read_bytes()
        try:
            svg = check_svg(raw.decode("utf-8"))
            check_flat_art(svg, palette)
            drawn[entry.file] = read_paths(svg, entry.file, palette, view_box)
        except (DesignError, FlatStyleError, UnicodeDecodeError) as error:
            raise DesignError(f"{entry.file}: {error}") from error
        files[entry.file] = raw
        licences.append(entry.licence_line())
    files[LICENCES_FILE] = licence_bytes
    files[RIG_FILE] = spec_bytes

    # Check 7: the figure is the rest parts, path for path. No raster is drawn, so no tolerance.
    rest = [
        path
        for name in sorted_parts(spec)
        if spec.parts[name].rest
        for path in drawn[part_file(name)]
    ]
    if drawn[FULL_ART] != rest:
        raise DesignError(
            f"{FULL_ART}: its paths are not the paths of the rest-pose parts in z order "
            f"({len(drawn[FULL_ART])} against {len(rest)}). Build it with split_rig.py."
        )
    paths = {
        name: tuple((path.d, path.fill) for path in drawn[part_file(name)]) for name in spec.parts
    }
    if dog or is_posable(spec.parts):
        for part_paths in paths.values():
            for d, _ in part_paths:
                map_path(d, lambda across, down: (across, down))  # a pose can turn every path
    return Rig(spec, folder, files, tuple(licences), paths)


def plain_number(value: float) -> int | float:
    return int(value) if float(value).is_integer() else value


def _file_entry(rig: Rig, file_name: str, shown: str = SHOWN_RIGS_DIR) -> dict:
    return {
        "licence": f"{shown}/{rig.spec.id}/{LICENCES_FILE}",
        "path": f"{shown}/{rig.spec.id}/{file_name}",
        "sha256": hashlib.sha256(rig.files[file_name]).hexdigest(),
    }


def part_entry(rig: Rig, name: str, shown: str = SHOWN_RIGS_DIR) -> dict:
    part = rig.spec.parts[name]
    return {
        "part": name,
        **_file_entry(rig, part_file(name), shown),
        "pivot": [plain_number(value) for value in part.pivot],
        "parent": part.parent,
        "z": part.z,
        "swap": part.swap,
        "rest": part.rest,
    }


def _pose_entry(name: str, pose) -> dict:
    return {
        "name": name,
        "turns": {part: plain_number(value) for part, value in pose.turns.items()},
        "swaps": pose.swaps(),
        "front": list(pose.front),
    }


def dog_vocabulary_entry(parts: dict[str, Piece], folder: Path) -> dict:
    """The poses of a dog rig, each composed once against its parts."""
    poses = load_dog_poses(folder)
    for pose in poses.values():
        check_choices(parts, pose.turns, pose.swaps(), pose.front)
    return {"poses": [_pose_entry(name, pose) for name, pose in poses.items()]}


def vocabulary_entry(parts: dict[str, Piece], folder: Path | None = None) -> dict:
    """The poses and expressions of a posable rig, in the pack's words: turns and swaps. Each is
    composed once, so a pose that names a part the rig lacks stops the pack."""
    if not is_posable(parts):
        return {}
    poses = load_poses(folder)
    expressions = load_expressions(folder)
    for pose in poses.values():
        check_choices(parts, pose.turns, pose.swaps(), pose.front)
    for expression in expressions.values():
        check_choices(parts, {}, expression.swaps())
    return {
        "poses": [_pose_entry(name, pose) for name, pose in poses.items()],
        "expressions": [
            {"name": name, "swaps": expression.swaps()} for name, expression in expressions.items()
        ],
    }


def rig_asset(rig: Rig) -> dict:
    """The `assets.characters[]` entry of the video pack (ADR 0036, ADR 0040, ADR 0042)."""
    spec = rig.spec
    dog = spec.kind == DOG
    parts = [part_entry(rig, name) for name in sorted_parts(spec)]
    return {
        **(
            dog_vocabulary_entry(rig.pieces(), rig.folder)
            if dog
            else vocabulary_entry(rig.pieces())
        ),
        "role": "companion" if dog else "detective",
        "id": spec.id,
        "name": spec.name,
        "name_source": spec.name_source,
        "viewbox": [plain_number(value) for value in spec.viewbox],
        "full": _file_entry(rig, FULL_ART),
        "parts": parts,
    }


def character_file_problems(characters: list[dict], root: Path) -> list[str]:
    """Check 3 on the finished document: each named file exists under `root`, its sha256 matches,
    and its licence file has an entry for it. Empty when all hold."""
    problems = []
    for character in characters:
        full = [character["full"]] if "full" in character else []
        for entry in [*full, *character["parts"]]:
            path = root / entry["path"]
            if not path.is_file():
                problems.append(f"{entry['path']} does not exist")
                continue
            if hashlib.sha256(path.read_bytes()).hexdigest() != entry["sha256"]:
                problems.append(f"{entry['path']} differs from its recorded sha256")
            licence = root / entry["licence"]
            if not licence.is_file():
                problems.append(f"{entry['licence']} does not exist")
            elif f'file = "{path.name}"' not in licence.read_text(encoding="utf-8"):
                problems.append(f"{entry['licence']} has no entry for {path.name}")
    return problems


__all__ = [
    "FULL_ART",
    "LIMB_PARTS",
    "OPTIONAL_PARTS",
    "POSABLE_SWAPS",
    "REQUIRED_PARTS",
    "RIGS_DIR",
    "SWAP_GROUPS",
    "Rig",
    "character_file_problems",
    "DOG",
    "DOG_OPTIONAL_PARTS",
    "DOG_PARTS",
    "is_posable",
    "part_entry",
    "posable_problems",
    "vocabulary_entry",
    "load_rig",
    "rig_asset",
]
