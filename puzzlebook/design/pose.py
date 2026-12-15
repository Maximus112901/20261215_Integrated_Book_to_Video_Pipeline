"""Poses and expressions of a rig, and the composer that turns them into path data (ADR 0040).

A pose is joint angles and a state for each hand; an expression is an eye, brow and mouth state.
Both name parts, so one file of each serves every rig. The composer rewrites coordinates, so the
result holds no `transform` and a book's SVG reader can draw it. Pure apart from the two loaders.
"""

import math
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

from pydantic import BaseModel, ConfigDict, ValidationError

from puzzlebook.core.pdf import FONT_DIR
from puzzlebook.design.design_folder import DesignError, read_toml

VOCABULARY_DIR = FONT_DIR.parent / "rigs"
POSES_FILE = "poses.toml"
EXPRESSIONS_FILE = "expressions.toml"
# Absolute commands whose numbers are x, y pairs. H and V hold one axis, which cannot be rotated.
# SVG allows ".5" and "5.", and a missed form would move a point with no error.
NUMBER = r"[+-]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][+-]?\d+)?"
_TOKEN = re.compile(rf"[MLCQZ]|{NUMBER}")
_REFUSED = re.compile(r"[^MLCQZ0-9eE+\-.,\s]")
_MAX_TURN = 180


class Pose(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    turns: dict[str, float] = {}  # part -> degrees about its pivot, clockwise on the page
    hand_left: str = "hand_left_open"
    hand_right: str = "hand_right_open"
    front: tuple[str, ...] = ()  # parts drawn over everything else, with their children

    def swaps(self) -> dict[str, str]:
        return {"hand_left": self.hand_left, "hand_right": self.hand_right}


class DogPose(BaseModel):
    """A companion dog's pose (ADR 0042). Sitting swaps each hind leg for a haunch, because no
    turn of a straight leg makes one."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    turns: dict[str, float] = {}
    hind_far: str = "leg_back_far"
    hind_near: str = "leg_back_near"
    front: tuple[str, ...] = ()

    def swaps(self) -> dict[str, str]:
        return {"hind_far": self.hind_far, "hind_near": self.hind_near}


class Expression(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    eyes: str
    brows: str
    mouth: str

    def swaps(self) -> dict[str, str]:
        return self.model_dump()


@dataclass(frozen=True)
class Piece:
    """One part as the composer sees it: its place in the tree and its (d, fill) paths."""

    pivot: tuple[float, float]
    parent: str | None
    z: int
    swap: str | None
    rest: bool
    paths: tuple[tuple[str, str], ...]


def _load(path: Path, model: type[BaseModel]) -> dict:
    data, _ = read_toml(path)
    try:
        found = {name: model.model_validate(value) for name, value in data.items()}
    except ValidationError as error:
        raise DesignError(f"{path}: {error}") from error
    if not found:
        raise DesignError(f"{path} names nothing")
    return found


def load_poses(folder: Path | None = None) -> dict[str, Pose]:
    return _load((folder or VOCABULARY_DIR) / POSES_FILE, Pose)


def load_dog_poses(folder: Path) -> dict[str, DogPose]:
    """A dog's poses live in its own rig folder: they fit that dog's parts only."""
    return _load(folder / POSES_FILE, DogPose)


def load_expressions(folder: Path | None = None) -> dict[str, Expression]:
    return _load((folder or VOCABULARY_DIR) / EXPRESSIONS_FILE, Expression)


def number(value: float) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def map_path(data: str, point) -> str:
    """The path with `point` applied to every coordinate pair, or DesignError."""
    refused = _REFUSED.search(data)
    if refused:
        raise DesignError(f"a posed path may use only M, L, C, Q and Z, not {refused.group()!r}")
    unread = _TOKEN.sub(" ", data).replace(",", " ").strip()
    if unread:
        raise DesignError(f"a path holds text that is no command or number: {unread[:20]!r}")
    output: list[str] = []
    pair: list[float] = []
    for token in _TOKEN.findall(data):
        if token.isalpha():
            if pair:
                raise DesignError("a path has an odd number of coordinates")
            output.append(token)
            continue
        pair.append(float(token))
        if len(pair) == 2:
            moved_x, moved_y = point(pair[0], pair[1])
            separator = "" if output and output[-1].isalpha() else " "
            output.append(f"{separator}{number(moved_x)} {number(moved_y)}")
            pair = []
    if pair:
        raise DesignError("a path has an odd number of coordinates")
    return "".join(output)


def _turn(
    point: tuple[float, float], degrees: float, pivot: tuple[float, float]
) -> tuple[float, float]:
    radians = math.radians(degrees)
    cos, sin = math.cos(radians), math.sin(radians)
    dx, dy = point[0] - pivot[0], point[1] - pivot[1]
    return pivot[0] + dx * cos - dy * sin, pivot[1] + dx * sin + dy * cos


def _chain(parts: Mapping[str, Piece], name: str) -> list[str]:
    """The part and its parents, the part first: the order in which their turns apply."""
    names: list[str] = []
    while name:
        if name in names or name not in parts:
            raise DesignError(f"part {name}: its parents do not lead to a root")
        names.append(name)
        name = parts[name].parent
    return names


def check_tree(parts: Mapping) -> None:
    """Every part's parents lead to a root, or DesignError."""
    for name in parts:
        _chain(parts, name)


def check_choices(
    parts: Mapping[str, Piece],
    turns: Mapping[str, float],
    swaps: Mapping[str, str],
    front: tuple[str, ...] = (),
) -> None:
    unknown = sorted((set(turns) | set(front)) - set(parts))
    if unknown:
        raise DesignError(f"the pose names parts the rig does not have: {', '.join(unknown)}")
    if any(not -_MAX_TURN <= degrees <= _MAX_TURN for degrees in turns.values()):
        raise DesignError(f"a turn is at most {_MAX_TURN} degrees either way")
    for group, name in swaps.items():
        if name not in parts or parts[name].swap != group:
            raise DesignError(f"{name!r} is not a state of the rig's {group!r}")


def compose(
    parts: Mapping[str, Piece],
    turns: Mapping[str, float] | None = None,
    swaps: Mapping[str, str] | None = None,
    front: tuple[str, ...] = (),
) -> list[tuple[str, str]]:
    """The (d, fill) paths of the figure in drawing order. A group not named in `swaps` draws its
    rest state."""
    turns, swaps = turns or {}, swaps or {}
    check_choices(parts, turns, swaps, front)
    drawn: list[tuple[str, str]] = []

    def order(part: str) -> tuple:
        return (bool(set(front) & set(_chain(parts, part))), parts[part].z, part)

    for name in sorted(parts, key=order):
        piece = parts[name]
        if piece.swap and swaps.get(piece.swap):
            if swaps[piece.swap] != name:
                continue
        elif not piece.rest:
            continue
        chain = [
            (turns[step], parts[step].pivot) for step in _chain(parts, name) if turns.get(step)
        ]

        def point(across: float, down: float, chain=chain) -> tuple[float, float]:
            moved = (across, down)
            for degrees, pivot in chain:
                moved = _turn(moved, degrees, pivot)
            return moved

        drawn += [(map_path(d, point) if chain else d, fill) for d, fill in piece.paths]
    return drawn


def svg_of(paths: list[tuple[str, str]], view_box: tuple[float, ...]) -> str:
    box = " ".join(number(value) for value in view_box)
    body = "".join(f'<path d="{d}" fill="{fill}"/>' for d, fill in paths)
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{box}">{body}</svg>'


def bounds(paths: list[tuple[str, str]]) -> tuple[float, float, float, float]:
    """Left, top, right, bottom of every coordinate; curve handles count, which only widens it."""
    values = [float(token) for d, _ in paths for token in _TOKEN.findall(d) if not token.isalpha()]
    if not values:
        raise DesignError("no coordinates to measure")
    xs, ys = values[0::2], values[1::2]
    return min(xs), min(ys), max(xs), max(ys)


# The sheet: the poses in one row, the faces in the row below.
SHEET_WIDTH, SHEET_HEIGHT = 2560, 960
_POSE_HEIGHT = 600
_FACE_SPAN = 3.0  # the face crop, in widths of the open eyes


def pose_box(view_box: tuple[float, ...]) -> tuple[float, float, float, float]:
    """The rig's viewbox, widened on each side: an outstretched arm reaches past it."""
    left, top, width, height = view_box
    return (left - width / 8, top, width * 1.25, height)


def face_box(parts: Mapping[str, Piece]) -> tuple[float, float, float, float]:
    left, top, right, bottom = bounds(list(parts["eyes_open"].paths))
    side = (right - left) * _FACE_SPAN
    return ((left + right - side) / 2, (top + bottom - side) / 2, side, side)


def sheet_html(
    parts: Mapping[str, Piece],
    view_box: tuple[float, ...],
    poses: Mapping[str, Pose],
    expressions: Mapping[str, Expression],
) -> str:
    """One page of SHEET_WIDTH x SHEET_HEIGHT: every pose, then every face. A figure with no
    expressions (a dog) has the pose row only."""

    def cell(svg: str, label: str, width: float, height: float) -> str:
        sized = svg.replace("<svg ", f'<svg width="{width:.0f}" height="{height:.0f}" ', 1)
        return f"<figure>{sized}<figcaption>{label}</figcaption></figure>"

    pose_width = SHEET_WIDTH / len(poses)
    figures = [
        cell(
            svg_of(compose(parts, pose.turns, pose.swaps(), pose.front), pose_box(view_box)),
            name,
            pose_width,
            _POSE_HEIGHT,
        )
        for name, pose in poses.items()
    ]
    face_width = SHEET_WIDTH / max(len(expressions), 1)
    box = face_box(parts) if expressions else None
    faces = [
        cell(svg_of(compose(parts, swaps=expression.swaps()), box), name, face_width, face_width)
        for name, expression in expressions.items()
    ]
    return (
        '<!doctype html><meta charset="utf-8"><style>html,body{margin:0;background:#fff;'
        "font:20px sans-serif}div{display:flex}figure{margin:0;text-align:center}"
        "svg{display:block}</style>"
        f"<div>{''.join(figures)}</div><div>{''.join(faces)}</div>"
    )


__all__ = [
    "SHEET_HEIGHT",
    "SHEET_WIDTH",
    "DogPose",
    "Expression",
    "Piece",
    "Pose",
    "bounds",
    "check_choices",
    "check_tree",
    "compose",
    "load_dog_poses",
    "load_expressions",
    "load_poses",
    "map_path",
    "number",
    "sheet_html",
    "svg_of",
]
