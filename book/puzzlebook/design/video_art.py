"""A book's video records: designs/<slug>/video/ (ADR 0042).

The folder holds LICENCES.toml, case backgrounds (background-<n>.svg) and reference/. It stands
apart from interior/ and companion/ on purpose: the export hashes those two, so a record added there
would make a submitted book's export out of date for no printed change.

An [[approval]] says the owner allowed one case picture in a video, and names its sha256. An agent
writes one only to record an approval that the owner stated. A background is a whole model picture,
so the owner signs its likeness record, as for a cover composition (ADR 0028). Like the other gates
this proves that a record exists, not that it is true. Nothing is repaired.
"""

import hashlib
import re
import xml.etree.ElementTree as ElementTree
from datetime import date
from pathlib import Path
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError

from puzzlebook.core.paths import book_assets
from puzzlebook.design.design_folder import (
    COMPOSITION,
    LICENCES_FILE,
    MODEL_TRACED,
    OS_FILES,
    REFERENCE_FOLDER,
    VIDEO_FOLDER,
    AssetEntry,
    DesignError,
    check_parts,
    check_svg,
    read_toml,
    read_view_box,
)

_PICTURE = r"(?:case|scene)-[1-9]\d*\.svg"
_BACKGROUND = r"background-[1-9]\d*\.svg"
_WIDE = 16 / 9


class Approval(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    picture: str = Field(pattern=f"^{_PICTURE}$")  # a file of the book's interior/ folder
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")
    video_use: bool
    video_use_basis: str = Field(min_length=1)
    approved_by: Literal["owner"]
    approved_on: date


class BackgroundEntry(AssetEntry):
    file: str = Field(pattern=f"^{_BACKGROUND}$")
    video_use: bool
    video_use_basis: str = Field(min_length=1)


def video_folder(root: Path, slug: str) -> Path:
    return book_assets(root, slug) / VIDEO_FOLDER


def background_file(number: int) -> str:
    return f"background-{number}.svg"


def _records(folder: Path) -> tuple[dict[str, Approval], dict[str, BackgroundEntry]]:
    if not folder.is_dir():
        return {}, {}
    for found in folder.iterdir():
        name = found.name
        known = (
            name == LICENCES_FILE or name.casefold() in OS_FILES or re.fullmatch(_BACKGROUND, name)
        )
        if not known and not (name == REFERENCE_FOLDER and found.is_dir()):
            raise DesignError(f"{found} does not belong in a book's video folder")
    path = folder / LICENCES_FILE
    data, _ = read_toml(path)
    unknown = sorted(set(data) - {"approval", "asset"})
    tables = [data.get("approval", []), data.get("asset", [])]
    if unknown or not all(isinstance(table, list) for table in tables):
        raise DesignError(f"{path} may hold only [[approval]] and [[asset]] tables")
    try:
        approvals = [Approval.model_validate(item) for item in tables[0]]
        assets = [BackgroundEntry.model_validate(item) for item in tables[1]]
    except ValidationError as error:
        raise DesignError(f"{path}: {error}") from error
    by_picture = {approval.picture: approval for approval in approvals}
    by_file = {asset.file: asset for asset in assets}
    if len(by_picture) != len(approvals) or len(by_file) != len(assets):
        raise DesignError(f"{path} records one file twice")
    return by_picture, by_file


def approval_problem(folder: Path, picture: str, sha256: str) -> str | None:
    """Why this case picture may not go into a video; None when the owner approved these bytes."""
    approval = _records(folder)[0].get(picture)
    where = folder / LICENCES_FILE
    if approval is None:
        return f"{picture} has no [[approval]] for video use in {where}"
    if not approval.video_use:
        return f"{where} says video_use = false for {picture}"
    if approval.sha256 != sha256:
        return f"{picture} changed since its video approval in {where}"
    return None


def load_background(folder: Path, number: int) -> tuple[Path, str] | None:
    """The background of one case through its gate, as (file, sha256); None when it has none."""
    name = background_file(number)
    entry = _records(folder)[1].get(name)
    file = folder / name
    if entry is None and not file.is_file():
        return None
    if entry is None or not file.is_file():
        raise DesignError(f"{folder}: {name} needs both the file and an [[asset]] entry")
    if entry.licence != MODEL_TRACED or not entry.commercial_use or not entry.video_use:
        raise DesignError(
            f"{name} needs licence {MODEL_TRACED!r} with commercial_use and video_use true"
        )
    if any(part.scope != COMPOSITION or part.character or part.companion for part in entry.part):
        raise DesignError(
            f'{name}: each part needs scope = "{COMPOSITION}" and shows no character or companion'
        )
    check_parts(folder, entry)  # model licence, reference file and the owner's likeness record
    raw = file.read_bytes()
    try:
        svg = check_svg(raw.decode("utf-8"))
    except (DesignError, UnicodeDecodeError) as error:
        raise DesignError(f"{name}: {error}") from error
    _, _, width, height = read_view_box(ElementTree.fromstring(svg), name)
    if not height or abs(width / height - _WIDE) > 0.02:
        raise DesignError(f"{name}: a background is 16:9")
    return file, hashlib.sha256(raw).hexdigest()


__all__ = [
    "Approval",
    "approval_problem",
    "background_file",
    "load_background",
    "video_folder",
]
