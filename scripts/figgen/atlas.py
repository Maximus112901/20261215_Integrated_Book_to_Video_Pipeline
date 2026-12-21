"""A sprite atlas: every pose of a rig drawn once into one PNG, with a JSON manifest (ADR 0013).

The manifest says where each frame is in the picture, where its feet touch the ground, where the
hands and head are (so a game or a video tool can attach a prop or a bubble without a skeleton)
and which frames form an animation. Frames are drawn on one fixed canvas, so a figure's ground
point is the same in every frame and frames swap without the figure jumping.

PyMuPDF and Pillow are imported only here, when an atlas is built.
"""

import io
import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .figure import build_pose_turns, figure_group, world_pivot
from .skeleton import CANVAS_W, CENTRE_X, FEET_Y, layout_for
from .spec import Spec
from .views import build_view_parts
from .vocab import load_expressions

FORMAT = "figgen-atlas"
VERSION = 1
PADDING = 2  # transparent pixels between frames, so a smoothed edge never bleeds into a neighbour
PER_ROW = 8
HEADROOM = 330  # canvas units above the head: an arm raised overhead, with a lantern
BELOW_FEET = 30
DEFAULT_FPS = 8
_CYCLE = re.compile(r"^(?P<name>.+)_(?P<index>\d+)$")
FRAME_KEYS = {"rect", "pose", "expression", "ground", "anchors"}
TOP_KEYS = {
    "format",
    "version",
    "id",
    "view",
    "generator",
    "image",
    "scale",
    "size",
    "frame",
    "ground",
    "frames",
    "animations",
}


class AtlasError(ValueError):
    """The manifest is not a valid figgen atlas manifest."""


@dataclass(frozen=True)
class Atlas:
    png: bytes
    manifest: dict


def _region(spec: Spec) -> tuple[float, float]:
    """The canvas rows every frame shows: (top, height)."""
    top = max(0.0, layout_for(spec).top_y - HEADROOM)
    return top, FEET_Y + BELOW_FEET - top


def _frame_svg(spec: Spec, pose: dict, expression: str, view: str, held: tuple[str, ...]) -> str:
    top, height = _region(spec)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 {top:g} {CANVAS_W} {height:g}">'
        f"{figure_group(spec, pose, expression, view, held)}</svg>"
    )


def _rasterise(svg: str, width: int):
    """One frame as an RGBA Pillow image with a transparent background."""
    import pymupdf
    from PIL import Image

    page = pymupdf.open(stream=svg.encode("utf-8"), filetype="svg")[0]
    zoom = width / page.rect.width
    pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom), alpha=True)
    return Image.open(io.BytesIO(pixmap.tobytes("png"))).convert("RGBA")


def _anchors(spec: Spec, parts: dict, pose: dict, scale: float) -> dict[str, list[float]]:
    """Where the hands, head and any held prop are in a frame, in frame pixels."""
    turns = build_pose_turns(parts, pose)
    thigh = math.dist(parts["leg_upper_right"].pivot, parts["leg_lower_right"].pivot)
    shift_x, shift_y = pose.get("shift", (0.0, 0.0))
    shift_y += pose.get("drop_thighs", 0.0) * thigh
    top, _ = _region(spec)
    wanted = {"head": "head", "hand_left": "hand_left_open", "hand_right": "hand_right_open"}
    wanted |= {name: name for name in parts if name.startswith("prop_")}
    found = {}
    for label, part in wanted.items():
        x, y = world_pivot(parts, turns, part)
        x += shift_x
        if pose.get("facing") == "left":
            x = CANVAS_W - x
        found[label] = [round(x * scale, 1), round((y + shift_y - top) * scale, 1)]
    return found


def _cycles(frames: list[tuple[str, str, str]], fps: int) -> dict[str, dict]:
    """Poses named name_1, name_2 ... are one animation, in numeric order."""
    groups: dict[str, list[tuple[int, str]]] = {}
    for frame_name, pose_name, expression in frames:
        match = _CYCLE.match(pose_name)
        if match:
            label = match["name"] + ("" if expression == "neutral" else f"@{expression}")
            groups.setdefault(label, []).append((int(match["index"]), frame_name))
    return {
        label: {"frames": [name for _, name in sorted(members)], "fps": fps, "loop": True}
        for label, members in groups.items()
        if len(members) > 1
    }


def build_atlas(
    spec: Spec,
    poses: dict[str, dict],
    view: str = "front",
    expressions: tuple[str, ...] = ("neutral",),
    held: tuple[str, ...] = (),
    scale: float = 0.25,
    image_name: str = "atlas.png",
    rig_id: str | None = None,
) -> Atlas:
    from PIL import Image

    faces = load_expressions()
    unknown = [name for name in expressions if name not in faces]
    if unknown:
        raise KeyError(f"unknown expressions {unknown}; known: {sorted(faces)}")
    parts = build_view_parts(spec, view, held)
    top, height = _region(spec)
    frame_w, frame_h = round(CANVAS_W * scale), round(height * scale)
    jobs = [(pose, expression) for pose in poses for expression in expressions]
    columns = min(PER_ROW, len(jobs))
    rows = -(-len(jobs) // columns)
    cell_w, cell_h = frame_w + PADDING, frame_h + PADDING
    sheet = Image.new("RGBA", (columns * cell_w + PADDING, rows * cell_h + PADDING), (0, 0, 0, 0))
    frames, listing = {}, []
    ground = [round(CENTRE_X * scale, 1), round((FEET_Y - top) * scale, 1)]
    for index, (pose_name, expression) in enumerate(jobs):
        pose = poses[pose_name]
        picture = _rasterise(_frame_svg(spec, pose, expression, view, held), frame_w)
        left = PADDING + (index % columns) * cell_w
        upper = PADDING + (index // columns) * cell_h
        sheet.paste(picture, (left, upper))
        name = pose_name if expression == "neutral" else f"{pose_name}@{expression}"
        frames[name] = {
            "rect": [left, upper, frame_w, frame_h],
            "pose": pose_name,
            "expression": expression,
            "ground": ground,
            "anchors": _anchors(spec, parts, pose, scale),
        }
        listing.append((name, pose_name, expression))
    buffer = io.BytesIO()
    sheet.save(buffer, format="PNG")
    manifest = {
        "format": FORMAT,
        "version": VERSION,
        "id": rig_id or spec.id,
        "view": view,
        "generator": "scripts/figgen (ADR 0013)",
        "image": image_name,
        "scale": scale,
        "size": list(sheet.size),
        "frame": [frame_w, frame_h],
        "ground": ground,
        "frames": frames,
        "animations": _cycles(listing, DEFAULT_FPS),
    }
    load_manifest(manifest)  # what is written is what the loader accepts
    return Atlas(buffer.getvalue(), manifest)


def manifest_text(manifest: dict) -> str:
    return json.dumps(manifest, indent=2) + "\n"


def _point(value: object, label: str) -> None:
    ok = isinstance(value, list) and len(value) == 2
    if not ok or any(isinstance(item, bool) or not isinstance(item, int | float) for item in value):
        raise AtlasError(f"{label} must be a list of two numbers")


def load_manifest(source: dict | Path | str) -> dict:
    """Read a manifest strictly. An unknown key, a frame outside the image, two frames that
    overlap or an animation naming a missing frame is an error, never repaired."""
    data = (
        json.loads(Path(source).read_text(encoding="utf-8"))
        if not isinstance(source, dict)
        else source
    )
    if data.get("format") != FORMAT or data.get("version") != VERSION:
        raise AtlasError(f"not a {FORMAT} version {VERSION} manifest")
    if set(data) != TOP_KEYS:
        raise AtlasError(f"manifest keys differ: {sorted(set(data) ^ TOP_KEYS)}")
    width, height = data["size"]
    frame_w, frame_h = data["frame"]
    _point(data["ground"], "ground")
    if not data["frames"]:
        raise AtlasError("an atlas needs at least one frame")
    taken: list[tuple[str, tuple[int, int, int, int]]] = []
    for name, frame in data["frames"].items():
        if set(frame) != FRAME_KEYS:
            raise AtlasError(f"frame {name}: keys differ: {sorted(set(frame) ^ FRAME_KEYS)}")
        left, upper, rect_w, rect_h = frame["rect"]
        if (rect_w, rect_h) != (frame_w, frame_h):
            raise AtlasError(f"frame {name}: its size is not the atlas frame size")
        if left < 0 or upper < 0 or left + rect_w > width or upper + rect_h > height:
            raise AtlasError(f"frame {name}: its rect is outside the image")
        for other, (ol, ou, ow, oh) in taken:
            if left < ol + ow and ol < left + rect_w and upper < ou + oh and ou < upper + rect_h:
                raise AtlasError(f"frames {other} and {name} overlap")
        taken.append((name, (left, upper, rect_w, rect_h)))
        _point(frame["ground"], f"frame {name} ground")
        for label, point in frame["anchors"].items():
            _point(point, f"frame {name} anchor {label}")
    for label, animation in data["animations"].items():
        missing = [name for name in animation["frames"] if name not in data["frames"]]
        if missing:
            raise AtlasError(f"animation {label} names missing frames {missing}")
        if set(animation) != {"frames", "fps", "loop"} or not animation["fps"] > 0:
            raise AtlasError(f"animation {label} needs frames, a positive fps and loop")
    return data
