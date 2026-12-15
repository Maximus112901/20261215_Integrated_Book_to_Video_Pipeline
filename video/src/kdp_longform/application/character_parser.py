"""Parse `assets.characters` of a video pack (ADR 0011, 0018 and 0019). The block is untrusted."""

import re

from kdp_longform.application.pack_fields import (
    SHA256_PATTERN,
    reject_duplicates,
    safe_relative_path,
)
from kdp_longform.application.strict_json import ObjectReader
from kdp_longform.domain.book import FileRef
from kdp_longform.domain.character import Character, CharacterPart, RigExpression, RigPose
from kdp_longform.domain.errors import PackError

ROLES = ("detective", "suspect")
# Format 5 adds the book's dog. Like the detective, it is one figure with a file of its own.
ROLES_FROM_5 = (*ROLES, "companion")
KIT_KEYS = ("body", "colour", "head")
COLOUR_PATTERN = re.compile(r"#[0-9A-Fa-f]{6}")


def parse_characters(
    reader: ObjectReader, version: int
) -> tuple[tuple[Character, ...], tuple[FileRef, ...]]:
    """Read `assets.characters` and their sprite sheets. A pack without the key has neither."""
    sheets: list[FileRef] = []
    characters = [
        _parse_character(item, version, sheets) for item in reader.optional_objects("characters")
    ]
    where = f"{reader.path}.characters"
    reject_duplicates([character.character_id for character in characters], where, "character id")
    for role in ("detective", "companion"):
        if version >= 4 and sum(character.role == role for character in characters) > 1:
            raise PackError(where, f"more than one {role}")
    return tuple(characters), tuple(sheets)


def _parse_character(reader: ObjectReader, version: int, sheets: list[FileRef]) -> Character:
    character_id = reader.text("id")
    name = reader.text("name")
    name_source = reader.text("name_source")
    x, y, width, height = reader.numbers("viewbox", 4)
    if width <= 0 or height <= 0:
        raise PackError(f"{reader.path}.viewbox", "width and height must be above 0")
    role = "detective"
    if version >= 4:
        role = reader.choice("role", ROLES_FROM_5 if version >= 5 else ROLES)
    full_path = full_sha256 = full_licence = ""
    # A suspect is a mix of kit parts, so the factory writes no one file for it.
    if role != "suspect":
        full_path, full_sha256, full_licence = _parse_file(reader.object("full"))
    part_readers = reader.objects("parts")
    if not part_readers:
        raise PackError(f"{reader.path}.parts", "must have at least one part")
    parts = tuple(_parse_part(item, version) for item in part_readers)
    _check_part_tree(parts, f"{reader.path}.parts")
    poses, expressions = (), ()
    if version >= 4:
        poses, expressions = _parse_vocabulary(reader, parts)
        if reader.has("sheet"):
            sheets.append(FileRef(*_parse_file(reader.object("sheet"))))
        if reader.has("kit"):
            kit = reader.object("kit")
            for key in KIT_KEYS:
                kit.text(key)
            kit.finish()
    reader.finish()
    order = [(part.z, part.name) for part in parts]
    if order != sorted(order):
        reader.warn("parts", "not sorted by z, then part name, the factory sorts them")
    return Character(
        character_id,
        name,
        name_source,
        (x, y, width, height),
        full_path,
        full_sha256,
        full_licence,
        parts,
        role,
        None,
        poses,
        expressions,
    )


def _parse_file(reader: ObjectReader) -> tuple[str, str, str]:
    path = safe_relative_path(reader, "path")
    sha256 = reader.text("sha256", pattern=SHA256_PATTERN)
    licence_path = safe_relative_path(reader, "licence")
    reader.finish()
    return path, sha256, licence_path


def _parse_vocabulary(
    reader: ObjectReader, parts: tuple[CharacterPart, ...]
) -> tuple[tuple[RigPose, ...], tuple[RigExpression, ...]]:
    """Poses and expressions. Every name in them must be a part or a swap group of this figure."""
    names = {part.name for part in parts}
    groups: dict[str, set[str]] = {}
    for part in parts:
        if part.swap is not None:
            groups.setdefault(part.swap, set()).add(part.name)
    poses = []
    for item in reader.optional_objects("poses"):
        name = item.text("name")
        turn_reader = item.object("turns")
        turns = []
        for part in turn_reader.names():
            if part not in names:
                raise PackError(f"{turn_reader.path}.{part}", "names no part")
            turns.append((part, turn_reader.number(part, minimum=-360, maximum=360)))
        front = tuple(item.texts("front"))
        if not set(front) <= names:
            raise PackError(f"{item.path}.front", "names no part")
        poses.append(RigPose(name, tuple(turns), _parse_swaps(item, groups), front))
        item.finish()
    expressions = []
    for item in reader.optional_objects("expressions"):
        expressions.append(RigExpression(item.text("name"), _parse_swaps(item, groups)))
        item.finish()
    for key, found in (("poses", poses), ("expressions", expressions)):
        reject_duplicates([each.name for each in found], f"{reader.path}.{key}", "name")
    return tuple(poses), tuple(expressions)


def _parse_swaps(reader: ObjectReader, groups: dict[str, set[str]]) -> tuple[tuple[str, str], ...]:
    swaps = reader.object("swaps")
    picked = []
    for group in swaps.names():
        part = swaps.text(group)
        if part not in groups.get(group, set()):
            raise PackError(f"{swaps.path}.{group}", f"{part!r} is no part of that swap group")
        picked.append((group, part))
    return tuple(picked)


def _parse_recolour(reader: ObjectReader) -> tuple[tuple[str, str], ...]:
    colours = reader.object("recolour")
    mapping: dict[str, str] = {}
    for old in colours.names():
        if COLOUR_PATTERN.fullmatch(old) is None or old.upper() in mapping:
            raise PackError(colours.path, f"not a colour, or named twice: {old!r}")
        mapping[old.upper()] = colours.text(old, pattern=COLOUR_PATTERN).upper()
    return tuple(sorted(mapping.items()))


def _parse_part(reader: ObjectReader, version: int) -> CharacterPart:
    name = reader.text("part")
    parent = reader.nullable_text("parent")
    path = safe_relative_path(reader, "path")
    sha256 = reader.text("sha256", pattern=SHA256_PATTERN)
    # Every character file needs a licence, so null is an error here, unlike the cover PDF.
    licence_path = safe_relative_path(reader, "licence")
    pivot_x, pivot_y = reader.numbers("pivot", 2)
    z = reader.integer("z")
    rest = reader.boolean("rest")
    swap = reader.nullable_text("swap")
    recolour = ()
    if version >= 4 and reader.has("recolour"):
        recolour = _parse_recolour(reader)
    reader.finish()
    if swap is None and not rest:
        raise PackError(reader.path, "a part outside a swap group must have rest true")
    return CharacterPart(
        name, parent, path, sha256, licence_path, (pivot_x, pivot_y), z, rest, swap, recolour
    )


def _check_part_tree(parts: tuple[CharacterPart, ...], path: str) -> None:
    names = [part.name for part in parts]
    reject_duplicates(names, path, "part name")
    roots = [part for part in parts if part.parent is None]
    if len(roots) != 1:
        raise PackError(path, f"must have exactly one part with parent null, found {len(roots)}")
    for i, part in enumerate(parts):
        if part.parent is not None and part.parent not in names:
            raise PackError(f"{path}[{i}].parent", f"names no part: {part.parent!r}")
    # Every part must hang from the root. A part that does not sits in a cycle.
    reached = {roots[0].name}
    frontier = [roots[0].name]
    while frontier:
        parent = frontier.pop()
        for part in parts:
            if part.parent == parent and part.name not in reached:
                reached.add(part.name)
                frontier.append(part.name)
    for i, part in enumerate(parts):
        if part.name not in reached:
            raise PackError(f"{path}[{i}].parent", f"parent cycle through {part.name!r}")
    groups = sorted({part.swap for part in parts if part.swap is not None})
    for group in groups:
        at_rest = sum(1 for part in parts if part.swap == group and part.rest)
        if at_rest != 1:
            raise PackError(
                path, f"swap group {group!r} must have exactly one rest part, found {at_rest}"
            )
