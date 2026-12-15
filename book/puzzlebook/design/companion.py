"""A book's companion: designs/<slug>/companion/ (ADR 0032).

The folder holds companion.toml (the same fields as character.toml), the colour master.svg, the grey
grey.svg, LICENCES.toml and reference/. Loading it is one commercial-use gate. Like the character
gate it proves that a record exists, not that it is true. The owner signs the master's likeness
record. Scene prompts, scene jobs and a build with case scenes of a companion pack run this gate.
"""

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path

from puzzlebook.core.paths import book_assets
from puzzlebook.design.character import CharacterSpec, read_figure
from puzzlebook.design.design_folder import (
    COMPANION_FOLDER,
    COMPOSITION,
    GREYS,
    LICENCES_FILE,
    MODEL_TRACED,
    OS_FILES,
    REFERENCE_FOLDER,
    SCENE,
    AssetEntry,
    DesignError,
    check_parts,
    check_svg,
    find_asset,
    read_licences,
)
from puzzlebook.design.flat_style import FlatStyleError, check_flat_art

COMPANION_FILE = "companion.toml"
MASTER_ART = "master.svg"
GREY_ART = "grey.svg"  # the picture scenes are drawn from, rendered on white
_ID = re.compile(r"[a-z0-9]+(-[a-z0-9]+)*")


@dataclass(frozen=True)
class Companion:
    spec: CharacterSpec
    art: dict[str, str]  # file name -> checked SVG
    licences: tuple[str, ...]  # one line per art file
    folder_hash: str  # sha256 of companion.toml, LICENCES.toml, the art and the references


def companion_folder(root: Path, slug: str) -> Path:
    return book_assets(root, slug) / COMPANION_FOLDER


def companion_reference_name(slug: str, companion_id: str) -> str:
    """The companion's grey picture in the image model's input folder. It is named after the book,
    because two books may each have a companion with one id."""
    return f"{slug}_{companion_id}_grey.png"


def _check_entry(companion_id: str, entry: AssetEntry) -> None:
    if entry.licence != MODEL_TRACED or not entry.commercial_use:
        raise DesignError(
            f"Companion art {entry.file!r} needs licence {MODEL_TRACED!r} with "
            "commercial_use = true"
        )
    for part in entry.part:
        if part.scope in (COMPOSITION, SCENE):
            raise DesignError(f"Companion art {entry.file!r} may not hold a model {part.scope}")
        if part.companion != companion_id or part.character:
            raise DesignError(
                f"Companion art {entry.file!r}: part {part.name!r} must say "
                f'companion = "{companion_id}" and name no character'
            )
    if entry.file == MASTER_ART and (
        entry.likeness is None or entry.likeness.checked_by != "owner"
    ):
        raise DesignError(
            f"Companion art {entry.file!r} needs an [asset.likeness] record that the owner has "
            "checked and signed (ADR 0032)"
        )


def load_companion(folder: Path, companion_id: str) -> Companion:
    """The companion's folder through the licence gate, or DesignError."""
    if not _ID.fullmatch(companion_id):
        raise DesignError(f"Not a companion id: {companion_id!r}")
    if not folder.is_dir():
        raise DesignError(f"Missing the companion folder {folder} (ADR 0032)")
    spec, spec_bytes, master_bytes = read_figure(folder, COMPANION_FILE, companion_id)

    assets, licence_bytes = read_licences(folder)
    expected = {COMPANION_FILE, LICENCES_FILE, MASTER_ART, GREY_ART}
    for path in folder.iterdir():
        known = path.name in expected or path.name.casefold() in OS_FILES
        if not known and not (path.name == REFERENCE_FOLDER and path.is_dir()):
            raise DesignError(f"{path} does not belong in a companion folder")
    unlisted = sorted({asset.file for asset in assets} - {MASTER_ART, GREY_ART})
    if unlisted:
        raise DesignError(f"{folder / LICENCES_FILE} lists other art: {', '.join(unlisted)}")

    art: dict[str, str] = {}
    licences = []
    parts = [spec_bytes, licence_bytes, master_bytes]
    for name in (MASTER_ART, GREY_ART):
        file = folder / name
        if not file.is_file():
            raise DesignError(f"Missing {file}")
        entry = find_asset(folder, assets, name)
        _check_entry(companion_id, entry)
        references = check_parts(folder, entry)
        art_bytes = file.read_bytes()
        palette = list(spec.colour_anchors.values()) if name == MASTER_ART else list(GREYS)
        try:
            svg = check_svg(art_bytes.decode("utf-8"))
            check_flat_art(svg, palette)
        except (DesignError, FlatStyleError, UnicodeDecodeError) as error:
            raise DesignError(f"{name}: {error}") from error
        art[name] = svg
        licences.append(entry.licence_line())
        parts += [name.encode(), art_bytes, *references]
    return Companion(spec, art, tuple(licences), hashlib.sha256(b"\0".join(parts)).hexdigest())
