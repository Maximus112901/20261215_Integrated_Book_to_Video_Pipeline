"""A rigged character as the video pack describes it (ADR 0002 and 0018). All fields are its own."""

from dataclasses import dataclass


@dataclass(frozen=True)
class CharacterPart:
    name: str  # the pack's `part`, unique inside its character
    parent: str | None  # name of the part this one hangs from; None for the root
    path: str  # relative to the factory project root
    sha256: str
    licence_path: str  # relative to the factory project root
    pivot: tuple[float, float]  # joint position in viewbox units
    z: int  # draw order, low first
    rest: bool  # drawn in the rest pose
    swap: str | None  # group of interchangeable parts, such as "eyes". Exactly one has `rest`
    # Format 4: (fill in the file, fill to draw), both upper case. The file keeps its colours.
    recolour: tuple[tuple[str, str], ...] = ()


@dataclass(frozen=True)
class RigPose:
    name: str
    turns: tuple[tuple[str, float], ...]  # (part, degrees clockwise on screen)
    swaps: tuple[tuple[str, str], ...]  # (swap group, part)
    front: tuple[str, ...]  # these parts and their children draw above all others


@dataclass(frozen=True)
class RigExpression:
    name: str
    swaps: tuple[tuple[str, str], ...]


@dataclass(frozen=True)
class Character:
    character_id: str
    name: str
    name_source: str  # who named it, for example "owner"
    viewbox: tuple[float, float, float, float]  # x, y, width, height
    # The whole character in one file. Plain fields: `book.py` imports this module.
    # All three are "" for a suspect: a kit suspect has no one file of its own.
    full_path: str
    full_sha256: str
    full_licence_path: str
    parts: tuple[CharacterPart, ...]  # in pack order
    role: str = "detective"  # or "suspect" or "companion"
    mystery: int | None = None  # the case of a suspect
    poses: tuple[RigPose, ...] = ()
    expressions: tuple[RigExpression, ...] = ()

    def pose(self, name: str) -> RigPose:
        for pose in self.poses:
            if pose.name == name:
                return pose
        raise ValueError(f"{self.character_id} has no pose {name!r}")

    def expression(self, name: str) -> RigExpression:
        for expression in self.expressions:
            if expression.name == name:
                return expression
        raise ValueError(f"{self.character_id} has no expression {name!r}")
