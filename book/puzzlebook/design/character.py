"""A series character's folder: assets/characters/<id>/ (ADR 0029).

The folder holds character.toml, a colour master, grey poses, LICENCES.toml and reference/. Loading
it is one commercial-use gate. Like the cover gate it proves that a record exists, not that it is
true. A story pack names its character: its case prompts, its scene prompts and a build with case
scenes run this gate. The cover does not use a character yet.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, ValidationError, field_validator

from puzzlebook.core.pdf import FONT_DIR
from puzzlebook.design.design_folder import (
    COMPOSITION,
    GREYS,
    HEX_COLOUR,
    LICENCES_FILE,
    MODEL_TRACED,
    REFERENCE_FOLDER,
    SCENE,
    AssetEntry,
    DesignError,
    check_parts,
    check_svg,
    find_asset,
    read_licences,
    read_toml,
)
from puzzlebook.design.flat_style import FlatStyleError, check_flat_art

CHARACTERS_DIR = FONT_DIR.parent / "characters"
CHARACTER_FILE = "character.toml"
MASTER_ART = "master.svg"
SERIES_FILE = "series.toml"
_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")
_POSE_FILE = re.compile(r"pose-p[1-9][0-9]*\.svg")


class CharacterSpec(BaseModel):
    """character.toml: who the character is, and which colours the tracer gives each of theirs."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    # One sentence that later goes into image and case prompts, so it stays short and on one line.
    description: str = Field(min_length=1, max_length=200)
    features: tuple[str, ...] = Field(min_length=5, max_length=5)
    master_reference: str  # file name inside reference/: the picture every pose was drawn from
    master_sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    # Colour seen in a generated picture -> the grey or the colour it is traced to.
    grey_anchors: dict[str, str] = Field(min_length=1)
    colour_anchors: dict[str, str] = Field(min_length=1)

    @field_validator("description")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if not value.strip() or not value.isprintable():
            raise ValueError("description must be one line of printable text")
        return value

    @field_validator("grey_anchors", "colour_anchors")
    @classmethod
    def _colours(cls, value: dict[str, str]) -> dict[str, str]:
        for seen, traced in value.items():
            if not HEX_COLOUR.match(seen) or not HEX_COLOUR.match(traced):
                raise ValueError('write anchors as "#RRGGBB" = "#RRGGBB"')
        return value

    @field_validator("grey_anchors")
    @classmethod
    def _greys(cls, value: dict[str, str]) -> dict[str, str]:
        for traced in value.values():
            if traced.upper() not in GREYS:
                greys = ", ".join(GREYS)
                raise ValueError(f"grey anchor {traced} is not one of the greys: {greys}")
        return value


@dataclass(frozen=True)
class Character:
    spec: CharacterSpec
    art: dict[str, str]  # file name -> checked SVG: the colour master and the grey poses
    licences: tuple[str, ...]  # one line per art file
    folder_hash: str  # sha256 of character.toml, LICENCES.toml, the art and the references


def _check_entry(character_id: str, entry: AssetEntry) -> None:
    if entry.licence != MODEL_TRACED or not entry.commercial_use:
        raise DesignError(
            f"Character art {entry.file!r} needs licence {MODEL_TRACED!r} with "
            "commercial_use = true"
        )
    for part in entry.part:
        if part.scope in (COMPOSITION, SCENE):
            raise DesignError(f"Character art {entry.file!r} may not hold a model {part.scope}")
        if part.character != character_id:
            raise DesignError(
                f"Character art {entry.file!r}: part {part.name!r} must say "
                f'character = "{character_id}"'
            )
    if entry.file == MASTER_ART and (
        entry.likeness is None or entry.likeness.checked_by != "owner"
    ):
        raise DesignError(
            f"Character art {entry.file!r} needs an [asset.likeness] record that the owner has "
            "checked and signed (ADR 0029)"
        )


def scene_reference_name(character_id: str) -> str:
    """The file in the image model's input folder that case scenes are drawn from: our own grey
    pose p1. A scene job names it, and tools/image_art/character_reference.py writes it."""
    return f"{character_id}_grey.png"


def read_figure(folder: Path, file_name: str, figure_id: str) -> tuple[CharacterSpec, bytes, bytes]:
    """The spec file of a character or a companion (ADR 0032) and the master reference it names:
    the spec, the spec file's bytes and the reference's bytes."""
    path = folder / file_name
    data, spec_bytes = read_toml(path)
    try:
        spec = CharacterSpec.model_validate(data)
    except ValidationError as error:
        raise DesignError(f"{path}: {error}") from error
    if spec.id != figure_id:
        raise DesignError(f"{path}: id {spec.id!r} does not match {figure_id!r}")

    master = folder / REFERENCE_FOLDER / spec.master_reference
    if Path(spec.master_reference).name != spec.master_reference or not master.is_file():
        raise DesignError(f"Missing master reference {master}")
    master_bytes = master.read_bytes()
    if hashlib.sha256(master_bytes).hexdigest() != spec.master_sha256:
        raise DesignError(f"{master} is not the picture recorded in {file_name} (SHA-256)")
    return spec, spec_bytes, master_bytes


class SeriesSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    series_line: str = Field(min_length=1, max_length=100)

    @field_validator("series_line")
    @classmethod
    def _one_line(cls, value: str) -> str:
        if not value.strip() or not value.isprintable():
            raise ValueError("series_line must be one line of printable text")
        return value


def series_line(character_id: str | None, root: Path | None = None) -> str | None:
    """The character's series line (ADR 0038), or None for no character or no series.toml."""
    if not character_id or not _ID.fullmatch(character_id):
        return None
    path = (root or CHARACTERS_DIR) / character_id / SERIES_FILE
    if not path.is_file():
        return None
    data, _ = read_toml(path)
    try:
        return SeriesSpec.model_validate(data).series_line
    except ValidationError as error:
        raise DesignError(f"{path}: {error}") from error


def load_character(character_id: str, root: Path | None = None) -> Character:
    """The character's folder through the licence gate, or DesignError."""
    if not _ID.fullmatch(character_id):
        raise DesignError(f"Not a character id: {character_id!r}")
    folder = (root or CHARACTERS_DIR) / character_id
    spec, spec_bytes, master_bytes = read_figure(folder, CHARACTER_FILE, character_id)

    assets, licence_bytes = read_licences(folder)
    files = sorted(folder.glob("*.svg"))
    names = {file.name for file in files}
    if MASTER_ART not in names:
        raise DesignError(f"Missing {folder / MASTER_ART}")
    unlisted = sorted({asset.file for asset in assets} - names)
    if unlisted:
        raise DesignError(f"{folder / LICENCES_FILE} lists missing art: {', '.join(unlisted)}")

    art: dict[str, str] = {}
    licences = []
    parts = [spec_bytes, licence_bytes, master_bytes]
    for file in files:
        if file.name != MASTER_ART and not _POSE_FILE.fullmatch(file.name):
            raise DesignError(f"{file} is not {MASTER_ART} or pose-p<n>.svg")
        entry = find_asset(folder, assets, file.name)
        _check_entry(character_id, entry)
        references = check_parts(folder, entry)
        art_bytes = file.read_bytes()
        palette = list(spec.colour_anchors.values()) if file.name == MASTER_ART else list(GREYS)
        try:
            svg = check_svg(art_bytes.decode("utf-8"))
            check_flat_art(svg, palette)
        except (DesignError, FlatStyleError, UnicodeDecodeError) as error:
            raise DesignError(f"{file.name}: {error}") from error
        art[file.name] = svg
        licences.append(entry.licence_line())
        parts += [file.name.encode(), art_bytes, *references]
    return Character(spec, art, tuple(licences), hashlib.sha256(b"\0".join(parts)).hexdigest())
