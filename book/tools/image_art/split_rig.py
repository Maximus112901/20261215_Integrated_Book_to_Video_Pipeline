"""Split a traced character picture into the part files of a rig (ADR 0036).

An outside tool run by hand: the app never imports it, and it needs shapely, which the project does
not depend on. It reads the colour trace of the neutral A-pose, a cuts.toml that says which polygon
of the picture belongs to which part, and the rig folder's rig.toml (viewbox, z and rest). It writes
one SVG per part and `character_full.svg`, the rest-pose parts in z order, so the full figure and
the parts share their paths exactly (the build's check 7 needs that).

cuts.toml, in the rig's viewbox (the trace is scaled to it with `scale`):

    scale = 0.5
    offset = [0, 0]               # optional: move the scaled trace; cuts use the moved points
    [[parts.head.cut]]            # a region of the picture; fills limits it to those colours
    polygon = [[400, 100], [600, 100], [600, 300], [400, 300]]
    fills = ["#84290A"]
    [parts.head]
    grow = 12                     # widen the region by this much, so a joint overlaps its parent
    skip = [{ polygon = [[420, 210], [610, 210], [610, 275], [420, 275]], fills = ["#5C0F1E"] }]
                                  # inside a cut: leave these fills out of this area (omit fills
                                  # to leave out every colour)
    [[parts.head.under]]          # hand-drawn shapes under the traced art (infill)
    fill = "#FEDBBF"
    polygon = [[450, 280], [550, 280], [550, 330], [450, 330]]
    [[parts.eyes_closed.over]]    # hand-drawn shapes above the traced art
    fill = "#14090B"
    line = [[470, 200], [500, 208], [530, 200]]
    width = 5                     # a line is a rounded shape of this width, not a stroke
    # other shapes: ellipse = [cx, cy, rx, ry]
    [parts.head]
    round = 6                 # round the corners of the part's traced art (silhouette opening),
                              # so a head, torso, foot or tail has no sharp cut end
    # `as = "#6B2408"` on a cut gives every piece of it one colour.

Joints are rounded (ADR 0041): a circle that is centred on a pivot looks the same at any turn, so a
bent joint shows no notch. A joint is measured once, and every part that meets there shares it:

    [joints.elbow_left]
    at = [677, 612]               # near the joint's middle, in viewbox units
    toward = [764, 773]           # along the limb: the width is measured across this line
    fills = ["#7B329E"]           # the limb's colours; give `radius` instead to skip measuring
    [parts.forearm_left.limb]
    from = "elbow_left"           # the part's pivot: moved to the measured centre in rig.toml
    to = "wrist_left"             # optional: the other end, joined to `from` by a smooth side
    flat = true                   # optional: the `to` end stays as drawn, like a cuff over a hand
    drawn = true                  # optional: keep the drawn outline, with its bites filled in
    tuck = true                   # optional, without `to`: nothing past the joint shows, as for a
                                  # hand whose wrist sits under a sleeve
    toward = [764, 773]           # needed only without `to`: where the part runs to
    keep = true                   # optional: keep the art before `from`, as under a coat at a hip
    fill = "#7B329E"

The traced art past an end is trimmed away, except at a `flat` end, before a `keep` start and on a
`tuck` part. A part with no `to` ends at `from`.

Usage, from the repository root:
  uv run --no-project --with shapely python tools/image_art/split_rig.py
    <cuts.toml> <traced.svg> <rig folder>
"""

import argparse
import re
import tomllib
import xml.etree.ElementTree as ElementTree
from pathlib import Path

from shapely import affinity
from shapely.geometry import LineString, Point, Polygon
from shapely.geometry.base import BaseGeometry
from shapely.geometry.polygon import orient
from shapely.ops import unary_union

CURVE_STEPS = 12
SPIKE = 6  # a drawn outline loses anything thinner than twice this: slivers of the body
SAMPLES = (4, 10, 16)  # distances from a joint at which the limb's width is measured
REACH = 90  # the longest half width a measurement looks for
BEYOND = 400  # how far past a joint the art is trimmed away
MIN_AREA = 2.0  # smaller pieces are slivers of a cut and are dropped
SIMPLIFY = 0.0  # drop points that move an edge by less than this, to keep the files small
_TOKEN = re.compile(r"[MLCZ]|-?\d+(?:\.\d+)?(?:[eE][+-]?\d+)?")
_SVG = "http://www.w3.org/2000/svg"


def _cubic(start, one, two, end):
    points = []
    for step in range(1, CURVE_STEPS + 1):
        along = step / CURVE_STEPS
        weights = [
            (1 - along) ** 3,
            3 * (1 - along) ** 2 * along,
            3 * (1 - along) * along**2,
            along**3,
        ]
        corners = (start, one, two, end)
        points.append(
            tuple(
                sum(weight * corner[axis] for weight, corner in zip(weights, corners, strict=True))
                for axis in (0, 1)
            )
        )
    return points


def read_shape(data: str) -> BaseGeometry:
    """The filled area of one traced path: subpaths combine by even-odd, so a hole stays a hole."""
    tokens = _TOKEN.findall(data)
    rings: list[list[tuple[float, float]]] = []
    index, ring, command = 0, [], ""
    while index < len(tokens):
        if tokens[index] in "MLCZ":
            command = tokens[index]
            index += 1
            if command == "Z":
                rings.append(ring)
                ring = []
            continue
        count = 6 if command == "C" else 2
        numbers = [float(value) for value in tokens[index : index + count]]
        index += count
        point = tuple(numbers[-2:])
        if command == "M":
            if ring:
                rings.append(ring)
            ring = [point]
        elif command == "L":
            ring.append(point)
        elif command == "C":
            ring += _cubic(ring[-1], tuple(numbers[0:2]), tuple(numbers[2:4]), point)
        else:
            raise ValueError(f"path command {command!r} is not handled")
    if ring:
        rings.append(ring)
    shape: BaseGeometry = Polygon()
    for points in rings:
        if len(points) >= 3:
            shape = shape.symmetric_difference(Polygon(points).buffer(0))
    return shape


def read_trace(
    path: Path, scale: float, offset: tuple[float, float] = (0, 0)
) -> list[tuple[str, BaseGeometry]]:
    """(fill, shape) for each traced path in drawing order, scaled to the rig's viewbox, then
    moved by `offset`: kit figures share one neck point (ADR 0040)."""
    shapes = []
    for element in ElementTree.parse(path).getroot().iter(f"{{{_SVG}}}path"):
        match = re.fullmatch(
            r"translate\(([^,]+),([^)]+)\)", element.attrib.get("transform", "translate(0,0)")
        )
        if not match:
            raise ValueError("a traced path has a transform other than translate")
        shape = affinity.translate(
            read_shape(element.attrib["d"]), float(match[1]), float(match[2])
        )
        shape = affinity.scale(shape, scale, scale, origin=(0, 0))
        shapes.append((element.attrib["fill"].upper(), affinity.translate(shape, *offset)))
    return shapes


def hand_shape(entry: dict) -> BaseGeometry:
    if "polygon" in entry:
        return Polygon(entry["polygon"])
    if "ellipse" in entry:
        cx, cy, rx, ry = entry["ellipse"]
        return affinity.scale(Point(cx, cy).buffer(1, 32), rx, ry)
    if "line" in entry:
        return LineString(entry["line"]).buffer(
            entry["width"] / 2, cap_style="round", join_style="round"
        )
    raise ValueError(f"a hand-drawn shape needs polygon, ellipse or line: {entry}")


def _number(value: float) -> str:
    text = f"{value:.1f}".rstrip("0").rstrip(".")
    return "0" if text in ("-0", "") else text


def path_data(shape: BaseGeometry) -> str:
    """Absolute M, L and Z only. Exterior rings run one way and holes the other, so the default
    non-zero fill leaves the holes empty."""
    pieces = []
    shape = shape.simplify(SIMPLIFY, preserve_topology=True)
    for polygon in getattr(shape, "geoms", [shape]):
        if polygon.is_empty or polygon.geom_type != "Polygon":
            continue
        polygon = orient(polygon, 1.0)
        for ring in [polygon.exterior, *polygon.interiors]:
            points = [f"{_number(x)} {_number(y)}" for x, y in list(ring.coords)[:-1]]
            pieces.append("M" + " L".join(points) + " Z")
    return " ".join(pieces)


def _unit(start, end) -> tuple[float, float]:
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = (dx * dx + dy * dy) ** 0.5
    if not length:
        raise ValueError(f"a joint needs two different points, not {start} twice")
    return dx / length, dy / length


def measure_joint(joint: dict, trace: list[tuple[str, BaseGeometry]]) -> tuple[tuple, float]:
    """The centre and radius of a joint: the middle and half the width of the limb that crosses it.
    The narrowest of a few samples, so the circle never stands out from the limb as a knob."""
    at = tuple(joint["at"])
    if "radius" in joint:
        return at, float(joint["radius"])
    fills = {fill.upper() for fill in joint["fills"]}
    limb = unary_union([shape for fill, shape in trace if fill in fills]).buffer(0.5)
    ux, uy = _unit(at, joint["toward"])
    found = []
    for along in SAMPLES:
        x, y = at[0] + ux * along, at[1] + uy * along
        across = LineString([(x - uy * REACH, y + ux * REACH), (x + uy * REACH, y - ux * REACH)])
        crossed = limb.intersection(across)
        pieces = [one for one in getattr(crossed, "geoms", [crossed]) if one.length > 0]
        if not pieces:
            continue
        nearest = min(pieces, key=lambda one: one.distance(Point(x, y)))
        middle = nearest.interpolate(0.5, normalized=True)
        found.append((nearest.length / 2, middle.x - ux * along, middle.y - uy * along))
    if not found:
        raise ValueError(f"no limb of {sorted(fills)} crosses the joint at {list(at)}")
    radius, x, y = min(found)
    return (round(x, 1), round(y, 1)), round(radius, 1)


def _past(centre, other) -> Polygon:
    """Everything on the far side of the joint from `other`."""
    ux, uy = _unit(other, centre)
    x, y = centre
    side = (-uy * BEYOND, ux * BEYOND)
    return Polygon(
        [
            (x + side[0], y + side[1]),
            (x - side[0], y - side[1]),
            (x - side[0] + ux * BEYOND, y - side[1] + uy * BEYOND),
            (x + side[0] + ux * BEYOND, y + side[1] + uy * BEYOND),
        ]
    )


def limb_shapes(limb: dict, joints: dict) -> tuple[BaseGeometry, BaseGeometry]:
    """(the rounded shape under a part's art, the region trimmed from its traced art)."""
    start, radius = joints[limb["from"]]
    disc = Point(start).buffer(radius, 32)
    if "to" not in limb:
        if limb.get("tuck"):
            return disc.intersection(_past(start, limb["toward"])), Polygon()
        return disc, _past(start, limb["toward"])
    end, end_radius = joints[limb["to"]]
    if limb.get("flat"):
        ux, uy = _unit(start, end)
        nx, ny = -uy * end_radius, ux * end_radius
        cap = LineString([(end[0] + nx, end[1] + ny), (end[0] - nx, end[1] - ny)])
    else:
        cap = Point(end).buffer(end_radius, 32)
    shape = unary_union([disc, cap]).convex_hull
    before = Polygon() if limb.get("keep") else _past(start, end)
    after = Polygon() if limb.get("flat") else _past(end, start)
    return shape.union(disc), unary_union([before, after])


def drawn_outline(pieces: list[BaseGeometry], shape: BaseGeometry) -> BaseGeometry:
    """The part's own outline around its rounded shape. The largest drawn piece, without its thin
    slivers, and the shape are wrapped together, which fills a bite out of an edge."""
    solid = unary_union(pieces).buffer(-SPIKE).buffer(SPIKE)
    found = [one for one in getattr(solid, "geoms", [solid]) if not one.is_empty]
    if not found:
        return shape
    return unary_union([max(found, key=lambda one: one.area), shape]).convex_hull


def round_ends(
    art: list[tuple[str, BaseGeometry]], radius: float
) -> list[tuple[str, BaseGeometry]]:
    """Clip a part's art to its silhouette opened by `radius`. A cut leaves straight edges and
    sharp corners where a part meets its parent. Opening (shrink, then grow) rounds each convex
    corner and drops spikes thinner than twice the radius, and touches nothing else."""
    opened = unary_union([piece for _, piece in art]).buffer(-radius).buffer(radius, 16)
    return [(fill, piece.intersection(opened)) for fill, piece in art]


def part_paths(
    name: str, plan: dict, trace: list[tuple[str, BaseGeometry]], joints: dict | None = None
) -> list[tuple[str, str]]:
    """(fill, d) pairs of one part: infill, then the cut art, then the shapes drawn above."""
    paths = []
    trimmed: BaseGeometry = Polygon()
    limb = plan.get("limb")
    rounded: BaseGeometry = Polygon()
    if limb:
        rounded, trimmed = limb_shapes(limb, joints or {})
        if not limb.get("drawn"):
            paths.append((limb["fill"].upper(), path_data(rounded)))
    for entry in plan.get("under", []):
        paths.append((entry["fill"].upper(), path_data(hand_shape(entry))))
    cuts = plan.get("cut", [])
    art: list[tuple[str, BaseGeometry]] = []
    for cut in cuts:
        region = Polygon(cut["polygon"]).buffer(plan.get("grow", 0))
        fills = {fill.upper() for fill in cut.get("fills", [])}
        skips = [
            (Polygon(skip["polygon"]), {fill.upper() for fill in skip.get("fills", [])})
            for skip in cut.get("skip", [])
        ]
        for fill, shape in trace:
            if fills and fill not in fills:
                continue
            piece = shape.intersection(region).difference(trimmed)
            for area, skipped in skips:
                if not skipped or fill in skipped:
                    piece = piece.difference(area)
            if piece.area >= MIN_AREA:
                art.append((cut.get("as", fill).upper(), piece))
    if plan.get("round") and art:
        art = round_ends(art, float(plan["round"]))
    if limb and limb.get("drawn"):
        fill = limb["fill"].upper()
        outline = drawn_outline([piece for _, piece in art], rounded)
        paths.append((fill, path_data(outline)))
        art = [(other, piece.intersection(outline)) for other, piece in art if other != fill]
    paths += [(fill, path_data(piece)) for fill, piece in art if piece.area >= MIN_AREA]
    for entry in plan.get("over", []):
        paths.append((entry["fill"].upper(), path_data(hand_shape(entry))))
    if not paths:
        raise ValueError(f"part {name} has no art")
    return paths


def write_svg(path: Path, view_box: list[float], paths: list[tuple[str, str]]) -> None:
    box = " ".join(_number(value) for value in view_box)
    body = "".join(f'<path d="{data}" fill="{fill}"/>' for fill, data in paths if data)
    path.write_text(
        f'<svg xmlns="{_SVG}" viewBox="{box}">{body}</svg>\n', encoding="utf-8", newline="\n"
    )


def move_pivots(text: str, pivots: dict[str, tuple[float, float]]) -> str:
    """rig.toml with the pivot of each named part set to its joint's centre."""
    for name, (x, y) in pivots.items():
        pattern = rf"(\[parts\.{re.escape(name)}\]\n(?:(?!\[).*\n)*?pivot = )\[[^\]]*\]"
        text, count = re.subn(pattern, rf"\g<1>[{_number(x)}, {_number(y)}]", text)
        if count != 1:
            raise ValueError(f"rig.toml has no pivot to move for part {name}")
    return text


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("cuts", type=Path)
    parser.add_argument("traced", type=Path)
    parser.add_argument("folder", type=Path)
    arguments = parser.parse_args()
    cuts = tomllib.loads(arguments.cuts.read_text(encoding="utf-8"))
    rig = tomllib.loads((arguments.folder / "rig.toml").read_text(encoding="utf-8"))
    trace = read_trace(arguments.traced, cuts["scale"], tuple(cuts.get("offset", (0, 0))))
    view_box = rig["viewbox"]
    joints = {name: measure_joint(joint, trace) for name, joint in cuts.get("joints", {}).items()}
    pivots = {
        name: joints[plan["limb"]["from"]][0]
        for name, plan in cuts["parts"].items()
        if "limb" in plan and name in rig["parts"]
    }
    if pivots:
        rig_file = arguments.folder / "rig.toml"
        moved = move_pivots(rig_file.read_text(encoding="utf-8"), pivots)
        rig_file.write_text(moved, encoding="utf-8", newline="\n")
    order = sorted(rig["parts"], key=lambda name: (rig["parts"][name]["z"], name))
    everything: dict[str, list[tuple[str, str]]] = {}
    for name in order:
        everything[name] = part_paths(name, cuts["parts"].get(name, {}), trace, joints)
        write_svg(arguments.folder / f"{name}.svg", view_box, everything[name])
    full = [
        pair for name in order if rig["parts"][name].get("rest", True) for pair in everything[name]
    ]
    write_svg(arguments.folder / "character_full.svg", view_box, full)
    covered = unary_union(
        [Polygon(cut["polygon"]) for plan in cuts["parts"].values() for cut in plan.get("cut", [])]
    )
    figure = unary_union([shape for _, shape in trace])
    print(f"wrote {len(order)} parts and character_full.svg to {arguments.folder}")
    print(
        f"figure area outside every cut: {figure.difference(covered).area:.0f} of {figure.area:.0f}"
    )


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError) as error:
        raise SystemExit(f"Error: {error}") from error
