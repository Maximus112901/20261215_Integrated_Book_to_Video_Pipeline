"""The suspect kit: a few posable figures whose heads and bodies swap (ADR 0040, ADR 0041).

The folder is assets/rigs/kit/. Each figure is a rig folder of its own, through the rig gate. They
share one viewbox and one neck pivot, so the head of any figure sits on the body of any other.
kit.toml lists the figures, their groups, the colour variants and the greys. A head goes only on a
body of its own group. LICENCES.toml holds one `[sheet]`: a picture of every allowed head and body,
the hashes of the figures it shows, the groups, and the owner's likeness record. A suspect mixed
from a signed sheet needs no record of their own. A changed figure or group no longer matches the
sheet, so the sheet must be made and signed again.
"""

import hashlib
from dataclasses import dataclass, replace
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from puzzlebook.design.design_folder import (
    GREYS,
    HEX_COLOUR,
    LICENCES_FILE,
    DesignError,
    Likeness,
    read_toml,
)
from puzzlebook.design.pose import Piece
from puzzlebook.design.rig import (
    FULL_ART,
    RIGS_DIR,
    SHOWN_RIGS_DIR,
    Rig,
    is_posable,
    load_rig,
    part_entry,
    plain_number,
    vocabulary_entry,
)

KIT_NAME = "kit"
KIT_DIR = RIGS_DIR / KIT_NAME
KIT_FILE = "kit.toml"
PLAIN = "plain"  # the colours as drawn
GROUPS = ("female", "male")


class KitSpec(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    figures: list[str]
    groups: dict[str, list[str]]  # group -> its figures; a head and a body share one group
    colours: dict[str, dict[str, dict[str, str]]] = {}  # variant -> body figure -> from -> to
    greys: dict[str, str]  # every colour of every figure and variant -> one of the six greys
    # figure -> its skin colours, light then shade. A body takes the skin of the head put on it.
    skin: dict[str, list[str]] = {}


class KitSheet(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    file: str
    sha256: str
    figures: dict[str, str]  # figure id -> sha256 of its full figure
    groups: dict[str, list[str]]  # the groups when the sheet was drawn
    likeness: Likeness | None = None


@dataclass(frozen=True)
class Kit:
    spec: KitSpec
    figures: dict[str, Rig]


@dataclass(frozen=True)
class Suspect:
    """The parts of one suspect: part -> (the figure it comes from, its piece, recoloured)."""

    body: str
    head: str
    colour: str
    sources: dict[str, str]
    pieces: dict[str, Piece]
    view_box: tuple[float, ...]


def is_head_part(parts, name: str) -> bool:
    """The head and everything that hangs from it."""
    while name and name != "head":
        name = parts[name].parent
    return name == "head"


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sorted_groups(groups: dict[str, list[str]]) -> dict[str, list[str]]:
    """The groups with their order taken out, so that a reordered list is no change."""
    return {name: sorted(members) for name, members in sorted(groups.items())}


def group_of(spec: KitSpec, figure: str) -> str:
    return next(name for name, members in spec.groups.items() if figure in members)


def allowed_pairs(spec: KitSpec) -> list[tuple[str, str]]:
    """Every (body, head) a suspect may be: the pairs the owner's sheet shows."""
    return [
        (body, head)
        for body in spec.figures
        for head in spec.figures
        if group_of(spec, body) == group_of(spec, head)
    ]


def read_kit(folder: Path | None = None, load=load_rig) -> Kit:
    """The figures and colours, checked, with no sheet record: what a sheet is made from. A review
    tool passes `load` to read candidate figures that the owner has not signed yet."""
    folder = folder or KIT_DIR
    data, _ = read_toml(folder / KIT_FILE)
    try:
        spec = KitSpec.model_validate(data)
    except ValidationError as error:
        raise DesignError(f"{folder / KIT_FILE}: {error}") from error
    if not spec.figures:
        raise DesignError(f"{folder / KIT_FILE}: the kit lists no figure")
    listed = sorted(name for members in spec.groups.values() for name in members)
    if set(spec.groups) - set(GROUPS) or listed != sorted(set(spec.figures)):
        raise DesignError(
            f"{folder / KIT_FILE}: [groups] must put each figure in one of {', '.join(GROUPS)}, "
            "once, and name no other figure"
        )
    figures = {name: load(name, folder) for name in spec.figures}
    for name, rig in figures.items():
        if not is_posable(rig.spec.parts):
            raise DesignError(f"kit figure {name} is not posable (ADR 0040)")
    first = figures[spec.figures[0]].spec
    for name, rig in figures.items():
        if (
            rig.spec.viewbox != first.viewbox
            or rig.spec.parts["head"].pivot != first.parts["head"].pivot
        ):
            raise DesignError(f"kit figure {name} needs the viewbox and neck pivot of the others")
    colours = {
        fill for rig in figures.values() for paths in rig.drawn.values() for _, fill in paths
    }
    for variant, bodies in spec.colours.items():
        unknown = sorted(set(bodies) - set(figures))
        if variant == PLAIN or unknown:
            raise DesignError(f"colour variant {variant!r}: unknown figure or reserved name")
        for mapping in bodies.values():
            for old, new in mapping.items():
                if not HEX_COLOUR.match(old) or not HEX_COLOUR.match(new):
                    raise DesignError(f"colour variant {variant!r}: colours look like #RRGGBB")
                colours.add(new.upper())
    # A body takes the skin of the head put on it, pair by pair: every figure needs the same count.
    if spec.skin:
        lengths = {len(tones) for tones in spec.skin.values()}
        if set(spec.skin) != set(figures) or len(lengths) != 1:
            raise DesignError(
                f"{folder / KIT_FILE}: [skin] needs every figure, each with as many colours"
            )
        for tones in spec.skin.values():
            if not all(HEX_COLOUR.match(tone) for tone in tones):
                raise DesignError(f"{folder / KIT_FILE}: [skin] colours look like #RRGGBB")
            colours.update(tone.upper() for tone in tones)
    greys = {colour.upper(): grey.upper() for colour, grey in spec.greys.items()}
    missing = sorted(colours - set(greys))
    if missing or set(greys.values()) - set(GREYS):
        raise DesignError(
            f"{folder / KIT_FILE}: [greys] must give one of the six greys for each colour; "
            f"missing {', '.join(missing) or 'none'}"
        )
    return Kit(spec, figures)


def _check_sheet(folder: Path, kit: Kit) -> None:
    data, _ = read_toml(folder / LICENCES_FILE)
    try:
        sheet = KitSheet.model_validate(data.get("sheet", {}))
    except ValidationError as error:
        raise DesignError(f"{folder / LICENCES_FILE}: [sheet] {error}") from error
    path = folder / sheet.file
    if Path(sheet.file).name != sheet.file or not path.is_file():
        raise DesignError(f"the kit sheet {sheet.file!r} is not a file of {folder}")
    if _sha(path.read_bytes()) != sheet.sha256:
        raise DesignError("the kit sheet differs from its recorded sha256")
    current = {name: _sha(rig.files[FULL_ART]) for name, rig in kit.figures.items()}
    if sheet.figures != current:
        raise DesignError("the kit sheet does not show the current figures; make it again")
    if sorted_groups(sheet.groups) != sorted_groups(kit.spec.groups):
        raise DesignError("the kit sheet does not show the current groups; make it again")
    if sheet.likeness is None or sheet.likeness.checked_by != "owner":
        raise DesignError(
            "the kit sheet needs a [sheet.likeness] record that the owner has signed (ADR 0040). "
            "An agent never writes it."
        )


def load_kit(folder: Path | None = None) -> Kit:
    """The kit through its whole gate, the owner's sheet record included."""
    folder = folder or KIT_DIR
    kit = read_kit(folder)
    _check_sheet(folder, kit)
    return kit


def recolour(kit: Kit, body: str, head: str, colour: str) -> dict[str, str]:
    """From -> to for the body's parts: the colour variant, and the head's skin."""
    mapping = {
        old.upper(): new.upper()
        for old, new in kit.spec.colours.get(colour, {}).get(body, {}).items()
    }
    for old, new in zip(kit.spec.skin.get(body, []), kit.spec.skin.get(head, []), strict=False):
        if old.upper() != new.upper():
            mapping[old.upper()] = new.upper()
    return mapping


def suspect(kit: Kit, body: str, head: str, colour: str = PLAIN) -> Suspect:
    for label, name in (("body", body), ("head", head)):
        if name not in kit.figures:
            raise DesignError(
                f"{label} {name!r} is not a kit figure: {', '.join(sorted(kit.figures))}"
            )
    if group_of(kit.spec, body) != group_of(kit.spec, head):
        groups = "; ".join(
            f"{name}: {', '.join(members)}"
            for name, members in sorted_groups(kit.spec.groups).items()
        )
        raise DesignError(
            f"body {body!r} and head {head!r} are in different groups. Take both from one "
            f"group ({groups})"
        )
    colour = colour or PLAIN
    if colour != PLAIN and colour not in kit.spec.colours:
        names = ", ".join([PLAIN, *sorted(kit.spec.colours)])
        raise DesignError(f"colour {colour!r} is not a kit colour: {names}")
    mapping = recolour(kit, body, head, colour)
    sources, pieces = {}, {}
    for source, wanted_head in ((body, False), (head, True)):
        rig = kit.figures[source]
        pieces_of_rig = rig.pieces()
        for name, piece in pieces_of_rig.items():
            if is_head_part(pieces_of_rig, name) is not wanted_head:
                continue
            sources[name] = source
            if wanted_head:
                pieces[name] = piece
            else:
                paths = tuple((d, mapping.get(fill, fill)) for d, fill in piece.paths)
                pieces[name] = replace(piece, paths=paths)
    return Suspect(body, head, colour, sources, pieces, kit.figures[body].spec.viewbox)


def suspect_asset(
    kit: Kit, number: int, name: str, chosen: Suspect, kit_name: str = KIT_NAME
) -> dict:
    """The `assets.characters[]` entry of one suspect: parts of two kit figures. The video project
    applies `recolour` to a part's fills."""
    mapping = recolour(kit, chosen.body, chosen.head, chosen.colour)
    parts = []
    for part_name in sorted(chosen.pieces, key=lambda part: (chosen.pieces[part].z, part)):
        source = chosen.sources[part_name]
        entry = part_entry(kit.figures[source], part_name, f"{SHOWN_RIGS_DIR}/{kit_name}")
        recoloured = bool(mapping) and not is_head_part(chosen.pieces, part_name)
        parts.append(entry | ({"recolour": dict(mapping)} if recoloured else {}))
    box = [plain_number(value) for value in chosen.view_box]
    return {
        **vocabulary_entry(chosen.pieces),
        "role": "suspect",
        "id": f"suspect-{number}",
        "name": name,
        "name_source": "case",
        "kit": {"body": chosen.body, "head": chosen.head, "colour": chosen.colour},
        "viewbox": box,
        "parts": parts,
    }


__all__ = [
    "KIT_DIR",
    "PLAIN",
    "Kit",
    "Suspect",
    "allowed_pairs",
    "is_head_part",
    "load_kit",
    "read_kit",
    "suspect",
    "suspect_asset",
]
