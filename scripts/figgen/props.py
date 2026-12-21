"""Props: small flat vector objects with named anchors (ADR 0013, Phase 3).

A prop is drawn in its own coordinates with `y` pointing down. A hand-held prop's `grip` anchor is
the origin, and its long axis runs along +y, which is the forearm's direction at rest. A prop that
stands on something has a `base` or `seat` anchor. Colours are fixed here: a prop is not part of a
character's palette. Every prop is drawn by code, so each is `claude-drawn` like the figures.
"""

from dataclasses import dataclass

from . import shapes

Point = tuple[float, float]

WOOD, WOOD_SHADE, WOOD_DARK = "#8a5a2e", "#6e4622", "#52341a"
BRASS, IRON = "#b08d2f", "#3a2a1a"
GLASS, LAMP_GLASS, FLAME, FLAME_CORE = "#cfe8f2", "#ffe9a8", "#ff9a1f", "#ffe36a"
PAPER, PAPER_SHADE, INK = "#f6f1e3", "#d9d2bd", "#8a8578"
MUG, MUG_BAND, COFFEE = "#e8edf2", "#3b6ea5", "#4a2a14"


@dataclass(frozen=True)
class Prop:
    name: str
    svg: str
    anchors: dict[str, Point]
    level: bool = False  # hangs upright when held, whatever the arm does


def _rect(x: float, y: float, width: float, height: float, fill: str) -> str:
    return shapes.polygon([(x, y), (x + width, y), (x + width, y + height), (x, y + height)], fill)


def _ring(centre: Point, radius_x: float, radius_y: float, width: float, fill: str) -> str:
    def loop(rx: float, ry: float) -> str:
        x, y = centre
        n = shapes.number
        return (
            f"M{n(x - rx)} {n(y)} A{n(rx)} {n(ry)} 0 1 0 {n(x + rx)} {n(y)} "
            f"A{n(rx)} {n(ry)} 0 1 0 {n(x - rx)} {n(y)} Z"
        )

    data = loop(radius_x, radius_y) + " " + loop(radius_x - width, radius_y - width)
    return f'<path d="{data}" fill="{fill}" fill-rule="evenodd"/>'


def lantern() -> Prop:
    parts = [
        shapes.polygon([(-26, 24), (26, 24), (18, 12), (-18, 12)], IRON),
        _rect(-22, 24, 44, 68, LAMP_GLASS),
        shapes.polygon([(0, 38), (11, 66), (0, 80), (-11, 66)], FLAME),
        shapes.polygon([(0, 52), (5, 68), (0, 76), (-5, 68)], FLAME_CORE),
        *(_rect(x, 24, 4, 68, IRON) for x in (-24, -2, 20)),
        _rect(-28, 92, 56, 10, IRON),
        _ring((0, 4), 22, 20, 5, BRASS),
    ]
    anchors = {"grip": (0.0, 0.0), "base": (0.0, 102.0), "centre": (0.0, 58.0)}
    return Prop("lantern", "".join(parts), anchors, level=True)


def magnifier() -> Prop:
    parts = [
        shapes.path(shapes.capsule((0, 0), (0, 72), 6, 7), WOOD_DARK),
        shapes.ellipse((0, 106), 30, 30, GLASS),
        _ring((0, 106), 36, 36, 7, BRASS),
    ]
    return Prop("magnifier", "".join(parts), {"grip": (0.0, 0.0), "lens": (0.0, 106.0)})


def mug() -> Prop:
    parts = [
        _ring((0, 0), 14, 17, 6, MUG),
        _rect(-64, -28, 52, 62, MUG),
        _rect(-64, -6, 52, 9, MUG_BAND),
        shapes.ellipse((-38, -28), 26, 6, COFFEE),
    ]
    anchors = {"grip": (0.0, 0.0), "base": (-38.0, 34.0)}
    return Prop("mug", "".join(parts), anchors, level=True)


def key() -> Prop:
    parts = [
        _ring((0, 0), 15, 15, 6, BRASS),
        _rect(-3, 14, 6, 66, BRASS),
        _rect(3, 62, 11, 6, BRASS),
        _rect(3, 72, 8, 6, BRASS),
    ]
    return Prop("key", "".join(parts), {"grip": (0.0, 0.0)})


def paper() -> Prop:
    """A single sheet held in one hand, text toward the reader."""
    lines = [_rect(-30, 14 + index * 14, 60 if index % 3 else 44, 4, INK) for index in range(7)]
    return Prop("paper", _rect(-38, 4, 76, 112, PAPER) + "".join(lines), {"grip": (0.0, 4.0)})


def papers() -> Prop:
    """A stack of loose sheets lying on a desk, seen from the side and a little above."""
    sheets = []
    for index, (shift, tilt) in enumerate(((0, 0), (6, 3), (-4, 6))):
        top = -5 - index * 5
        sheets.append(
            shapes.polygon(
                [
                    (-62 + shift, top + 5),
                    (62 + shift, top + 5 - tilt),
                    (74 + shift, top - 5 - tilt),
                    (-50 + shift, top - 5),
                ],
                PAPER if index % 2 == 0 else PAPER_SHADE,
            )
        )
    return Prop("papers", "".join(sheets), {"base": (0.0, 0.0)})


def desk(height: float, width: float = 440.0) -> Prop:
    """A desk in side view. The origin is the left end of the top; `height` reaches the floor."""
    parts = [
        _rect(8, 26, 26, height - 26, WOOD_DARK),  # the far leg at the sitter's end
        _rect(width - 130, 26, 130, height - 26, WOOD_SHADE),
        *(_rect(width - 118, 40 + index * 48, 106, 38, WOOD) for index in range(3)),
        *(_rect(width - 74, 54 + index * 48, 18, 6, BRASS) for index in range(3)),
        _rect(0, 0, width, 26, WOOD),
    ]
    anchors = {
        "surface_left": (0.0, 0.0),
        "surface_mid": (width / 2, 0.0),
        "surface_right": (width, 0.0),
        "floor_left": (0.0, height),
    }
    return Prop("desk", "".join(parts), anchors)


def chair(seat_height: float, back_height: float = 250.0) -> Prop:
    """A chair in side view, facing right. The origin is the middle of the top of the seat."""
    parts = [
        _rect(-70, 22, 18, seat_height - 22, WOOD_DARK),  # far legs, shifted so both show
        _rect(74, 22, 18, seat_height - 22, WOOD_DARK),
        _rect(-84, 22, 20, seat_height - 22, WOOD_SHADE),
        _rect(60, 22, 20, seat_height - 22, WOOD_SHADE),
        _rect(-88, -back_height, 22, back_height + 22, WOOD),
        _rect(-88, 0, 176, 22, WOOD),
    ]
    return Prop("chair", "".join(parts), {"seat": (0.0, 0.0), "floor": (0.0, seat_height)})


HELD = {"lantern": lantern, "magnifier": magnifier, "mug": mug, "key": key, "paper": paper}
SCENE = {"papers": papers, "desk": desk, "chair": chair}


def held_prop(name: str) -> Prop:
    if name not in HELD:
        raise KeyError(f"unknown held prop {name!r}; known: {sorted(HELD)}")
    return HELD[name]()


def placed(prop: Prop, at: Point, rotate: float = 0.0, anchor: str | None = None) -> str:
    """The prop with `anchor` (or its origin) on the point `at`, turned clockwise by `rotate`."""
    ax, ay = prop.anchors[anchor] if anchor else (0.0, 0.0)
    return (
        f'<g transform="translate({shapes.number(at[0])} {shapes.number(at[1])}) '
        f'rotate({shapes.number(rotate)}) translate({shapes.number(-ax)} {shapes.number(-ay)})">'
        f"{prop.svg}</g>"
    )
