"""Torsos, skirts and the bag in every view (ADR 0013, Phase 5).

A coat or a dress has a bodice (the `torso` part, down to the hip) and a `skirt` part that hangs
from the hip, so it can swing with the legs. A bag hangs from a strap across the body.
"""

from . import shapes
from .skeleton import CENTRE_X, NECK, Layout
from .spec import Spec

SKIRT_FLARE = 44  # how far the hem opens beyond the hip, each side
HEM_BAND = 14


def _chin(layout: Layout) -> float:
    """Where the scaled head's chin really is, for the neck to meet it."""
    return layout.neck_y - NECK * layout.head_scale


def _neck(spec: Spec, layout: Layout, side: bool = False) -> str:
    top = layout.shoulder_y
    if side:
        capsule = shapes.capsule((CENTRE_X + 4, _chin(layout) - 6), (CENTRE_X + 2, top + 6), 22, 26)
    else:
        capsule = shapes.capsule((CENTRE_X, _chin(layout) - 6), (CENTRE_X, top + 6), 26, 30)
    return shapes.path(capsule, spec.palette["skin_shade"])


def _bodice(spec: Spec, layout: Layout) -> str:
    cx, top, hem = CENTRE_X, layout.shoulder_y, layout.hem_y
    half, hem_half = layout.shoulder_half, layout.hip_half / 2 + 56
    return shapes.path(
        f"M{cx - half} {top + 22} Q{cx - half} {top} {cx - half + 30} {top - 2} "
        f"L{cx + half - 30} {top - 2} Q{cx + half} {top} {cx + half} {top + 22} "
        f"L{cx + hem_half} {hem} L{cx - hem_half} {hem} Z",
        spec.palette["top"],
    )


def _stand_collar(spec: Spec, layout: Layout, from_behind: bool = False) -> str:
    """Two flaps standing up beside the neck."""
    cx, top = CENTRE_X, layout.shoulder_y
    inner = 10 if not from_behind else 4
    return "".join(
        shapes.polygon(
            [
                (cx + sign * inner, top + 8),
                (cx + sign * 32, top + 4),
                (cx + sign * 54, top - 46),
                (cx + sign * 24, top - 56),
            ],
            spec.palette["top_shade"],
        )
        for sign in (-1, 1)
    )


def torso_front(spec: Spec, layout: Layout) -> str:
    palette, cx = spec.palette, CENTRE_X
    top, hem = layout.shoulder_y, layout.hem_y
    hem_half = layout.hip_half / 2 + 56
    out = [_neck(spec, layout), _bodice(spec, layout)]
    if spec.outfit == "jacket":
        out.append(
            shapes.polygon(
                [(cx - 30, top - 2), (cx + 30, top - 2), (cx + 22, hem - 40), (cx - 22, hem - 40)],
                palette["shirt"],
            )
        )
        for sign in (-1, 1):
            out.append(
                shapes.polygon(
                    [
                        (cx + sign * 30, top - 2),
                        (cx + sign * 4, top + 70),
                        (cx + sign * 22, hem - 40),
                        (cx + sign * (hem_half - 20), hem),
                    ],
                    palette["top_shade"],
                )
            )
    elif spec.outfit == "sweater":
        out.append(shapes.ellipse((cx, top + 2), 36, 12, palette["top_shade"]))
    elif spec.outfit == "coat":
        out.append(_stand_collar(spec, layout))
        out.append(
            shapes.polygon(
                [(cx - 3, top + 24), (cx + 3, top + 24), (cx + 3, hem), (cx - 3, hem)],
                palette["top_shade"],
            )
        )
    else:  # dress: a V neckline of skin
        out.append(
            shapes.polygon(
                [(cx - 34, top - 2), (cx + 34, top - 2), (cx, top + 48)], palette["skin"]
            )
        )
    return "".join(out)


def torso_back(spec: Spec, layout: Layout) -> str:
    palette, cx = spec.palette, CENTRE_X
    top, hem = layout.shoulder_y, layout.hem_y
    out = [_neck(spec, layout), _bodice(spec, layout)]
    if spec.outfit == "coat":
        out.append(_stand_collar(spec, layout, from_behind=True))
    elif spec.outfit == "sweater":
        out.append(shapes.ellipse((cx, top + 2), 36, 12, palette["top_shade"]))
    if spec.outfit in ("jacket", "coat"):  # one seam down the back
        out.append(
            shapes.polygon(
                [(cx - 4, top + 20), (cx + 4, top + 20), (cx + 6, hem), (cx - 6, hem)],
                palette["top_shade"],
            )
        )
    return "".join(out)


def torso_side(spec: Spec, layout: Layout) -> str:
    palette, cx = spec.palette, CENTRE_X
    top, hem = layout.shoulder_y, layout.hem_y
    out = [
        _neck(spec, layout, side=True),
        shapes.path(
            f"M{cx - 50} {top + 20} Q{cx - 54} {top} {cx - 30} {top - 2} L{cx + 30} {top - 2} "
            f"Q{cx + 60} {top} {cx + 62} {top + 30} L{cx + 54} {hem} L{cx - 52} {hem} Z",
            palette["top"],
        ),
    ]
    if spec.outfit == "jacket":
        out.append(
            shapes.polygon(
                [(cx + 24, top - 2), (cx + 44, top - 2), (cx + 54, hem - 40), (cx + 38, hem - 40)],
                palette["shirt"],
            )
        )
    elif spec.outfit == "coat":  # a collar standing behind the neck
        out.append(
            shapes.polygon(
                [(cx - 30, top + 6), (cx - 26, top - 52), (cx + 12, top - 48), (cx + 22, top + 6)],
                palette["top_shade"],
            )
        )
    elif spec.outfit == "dress":
        out.append(
            shapes.polygon(
                [(cx + 26, top - 2), (cx + 52, top + 2), (cx + 36, top + 40)], palette["skin"]
            )
        )
    return "".join(out)


def has_skirt(spec: Spec) -> bool:
    return spec.outfit in ("coat", "dress")


def skirt_front(spec: Spec, layout: Layout) -> str:
    """The skirt of a coat or a dress, from just above the hip to the hem."""
    palette, cx = spec.palette, CENTRE_X
    top, hem = layout.hip_y - 24, layout.skirt_y
    waist = layout.hip_half / 2 + 56
    flare = waist + SKIRT_FLARE
    out = [
        shapes.polygon(
            [(cx - waist, top), (cx + waist, top), (cx + flare, hem), (cx - flare, hem)],
            palette["top"],
        ),
        shapes.polygon(
            [
                (cx - flare, hem - HEM_BAND),
                (cx + flare, hem - HEM_BAND),
                (cx + flare, hem),
                (cx - flare, hem),
            ],
            palette["top_shade"],
        ),
    ]
    if spec.outfit == "coat":
        out.append(
            shapes.polygon(
                [(cx - 3, top), (cx + 3, top), (cx + 4, hem - HEM_BAND), (cx - 4, hem - HEM_BAND)],
                palette["top_shade"],
            )
        )
    return "".join(out)


def skirt_side(spec: Spec, layout: Layout) -> str:
    palette, cx = spec.palette, CENTRE_X
    top, hem = layout.hip_y - 24, layout.skirt_y
    return "".join(
        [
            shapes.polygon(
                [
                    (cx - 54, top),
                    (cx + 62, top),
                    (cx + 62 + SKIRT_FLARE + 6, hem),
                    (cx - 54 - SKIRT_FLARE, hem),
                ],
                palette["top"],
            ),
            shapes.polygon(
                [
                    (cx - 54 - SKIRT_FLARE, hem - HEM_BAND),
                    (cx + 68 + SKIRT_FLARE, hem - HEM_BAND),
                    (cx + 68 + SKIRT_FLARE, hem),
                    (cx - 54 - SKIRT_FLARE, hem),
                ],
                palette["top_shade"],
            ),
        ]
    )


def bag(spec: Spec, layout: Layout, view: str, mirror: bool = False) -> str:
    """A cross-body bag: a strap from one shoulder to the opposite hip, and the bag there."""
    cx, top, hip = CENTRE_X, layout.shoulder_y, layout.hip_y
    colour = spec.palette["bag"]
    flap = shapes.lighten(colour, 0.18)
    if view == "side":
        strap_from, strap_to = (cx - 36, top + 4), (cx + 44, hip + 16)
        centre_x, width = cx + 14, 30
    else:
        hem_half = layout.hip_half / 2 + 56
        strap_from = (cx - layout.shoulder_half + 22, top + 4)
        strap_to = (cx + hem_half + 6, hip + 16)
        centre_x, width = cx + hem_half + 14, 40
        if mirror:
            strap_from, strap_to = (
                (2 * cx - strap_from[0], strap_from[1]),
                (2 * cx - strap_to[0], strap_to[1]),
            )
            centre_x = 2 * cx - centre_x
    y = hip + 26
    body = shapes.polygon(
        [
            (centre_x - width, y),
            (centre_x + width, y),
            (centre_x + width - 4, y + 66),
            (centre_x - width + 4, y + 66),
        ],
        colour,
    )
    lid = shapes.polygon(
        [
            (centre_x - width, y),
            (centre_x + width, y),
            (centre_x + width, y + 26),
            (centre_x, y + 40),
            (centre_x - width, y + 26),
        ],
        flap,
    )
    return shapes.path(shapes.capsule(strap_from, strap_to, 5, 5), colour) + body + lid
