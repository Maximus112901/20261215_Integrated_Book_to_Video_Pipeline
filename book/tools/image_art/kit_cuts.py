"""Write a suspect figure's cuts.toml and rig.toml from landmark points (ADR 0040).

An outside tool run by hand. A neutral front A-pose has the same layout every time, so a part's
polygon follows from a few points read off the traced picture. Hands, eyes, brows and mouths other
than the traced ones are drawn here, scaled to the figure's face. Every figure is moved so that its
neck is at NECK, so a head fits any body.

The landmarks file, in viewbox units of the unmoved trace (0..1024 x 0..1536):

    id = "kit-a"
    neck = [512, 380]            # where the head turns, at the chin line
    shoulder_right = [..]        # the figure's own right: on the left of the page
    elbow_right = [..]
    wrist_right = [..]           # and the same three with _left
    hip_right = [..]
    knee_right = [..]
    ankle_right = [..]           # and the same three with _left
    eye_right = [..]
    eye_left = [..]
    mouth = [..]
    brow_y = 215                 # the middle of the brows
    brow_drop = 4                # optional: draw the other brows this much lower
    arm_width = 40               # half the width of a sleeve
    hem = 1000                   # the lowest point of the torso's clothes
    head_box = [330, 60, 700, 400]
    side_right = [[..], [..]]    # the body's own edge from the armpit down to the hem
    side_left = [[..], [..]]
    patches = [[x, y, rx, ry]]   # optional: skin ellipses behind a gap in the head's trace
    ankle_half = 14              # optional: half the width of the leg end hidden in the shoe
    drawn_eyes = true            # optional: draw the open eyes, where the trace lost one
    [colours]                    # lists of the trace's fills
    skin = ["#..", "#.."]        # light, then shade
    hair = ["#.."]
    top = ["#.."]                # clothes of the torso and arms
    legs = ["#.."]
    shoes = ["#.."]
    face = ["#.."]               # eyes, mouth and other face details
    brows = ["#.."]              # the traced brows
    brow = "#.."                 # drawn brows
    lip = "#.."                  # drawn mouths
    dark = "#.."                 # drawn eyes
    mouth_inside = "#.."

Usage, from the repository root:
  uv run python tools/image_art/kit_cuts.py <landmarks.toml> <rig folder>
"""

import argparse
import math
import tomllib
from pathlib import Path

from puzzlebook.design.rig import POSABLE_SWAPS

NECK = (512, 395)
WHITE = "#FFFFFF"


# Parts whose traced art ends in a straight cut (Run D, C4). Arms and legs have round joints
# already (ADR 0041). The radius is in viewbox units; larger ones erase fine detail.
ROUNDED_PARTS = ("torso", "foot_right", "foot_left")
ROUND_RADIUS = 2.5


def _point(value) -> list[float]:
    return [round(float(value[0]), 1), round(float(value[1]), 1)]


def _quad(
    start, end, half: float, beyond: float = 0, before: float = 0, other: float | None = None
) -> list[list[float]]:
    """The band along start->end: `half` wide on one side, `other` (or `half`) on the other. The
    first side is the left of the direction on the page."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy)
    ux, uy = dx / length, dy / length
    nx, ny = -uy, ux
    other = half if other is None else other

    def at(along, across):
        return _point((start[0] + ux * along + nx * across, start[1] + uy * along + ny * across))

    return [
        at(-before, half),
        at(length + beyond, half),
        at(length + beyond, -other),
        at(-before, -other),
    ]


def plan(marks: dict) -> tuple:
    """The cut entries per part, the rig.toml parts, the offset that moves the neck to NECK, the
    joints and the limb of each part that has a rounded end."""
    offset = (NECK[0] - marks["neck"][0], NECK[1] - marks["neck"][1])
    moved = lambda name: (marks[name][0] + offset[0], marks[name][1] + offset[1])  # noqa: E731
    colours = marks["colours"]
    skin, hair = colours["skin"], colours["hair"]
    width = marks["arm_width"]
    left, top, right, bottom = marks["head_box"]
    left, right = left + offset[0], right + offset[0]
    top, bottom = top + offset[1], bottom + offset[1]
    eye_right, eye_left, mouth = moved("eye_right"), moved("eye_left"), moved("mouth")
    face = (eye_left[0] - eye_right[0]) / 86  # the detective's eyes are 86 apart
    middle = (eye_right[0] + eye_left[0]) / 2
    eye_y = (eye_right[1] + eye_left[1]) / 2

    def on_eyes(x, y):
        return _point((middle + (x - 510) * face, eye_y + (y - 235) * face))

    def on_mouth(x, y):
        return _point((mouth[0] + (x - 510) * face, mouth[1] + (y - 296) * face))

    cuts: dict[str, list[tuple[str, dict]]] = {}
    joints: dict[str, dict] = {}
    limbs: dict[str, dict] = {}

    def add(part, kind, **entry):
        cuts.setdefault(part, []).append((kind, entry))

    brow_y = marks["brow_y"] + offset[1]

    def on_brows(x, y):
        below = marks.get("brow_drop", 0)  # for brows that would hide in a fringe
        return _point((middle + (x - 510) * face, brow_y + below + (y - 197) * face))

    def box(x, y, half_width, half_height):
        corners = ((-1, -1), (1, -1), (1, 1), (-1, 1))
        return [_point((x + dx * half_width, y + dy * half_height)) for dx, dy in corners]

    half = (eye_left[0] - eye_right[0]) / 2
    # one box per brow: a single wide one would also take hair of the brows' colour
    brow_half = marks.get("brow_half", 8)
    brow_boxes = [box(eye[0], brow_y, 30, brow_half) for eye in (eye_right, eye_left)]
    drawn_eyes = marks.get("drawn_eyes", False)
    eye_box = box(middle, eye_y, half + 16, 13)
    mouth_box = box(mouth[0], mouth[1], 24, 8)
    head_fills = [*skin, *hair, *colours["face"], WHITE]
    # head: the whole face and hair, with the features lifted out and skin put under them
    for centre, radii in (
        ((eye_right[0], brow_y), (30, 11)),
        ((eye_left[0], brow_y), (30, 11)),
        (eye_right, (16, 14)),
        (eye_left, (16, 14)),
        (mouth, (28, 10)),
    ):
        add("head", "under", fill=skin[0], ellipse=[*_point(centre), *radii])
    for cx, cy, rx, ry in marks.get("patches", []):  # skin behind a gap that the trace left
        add(
            "head",
            "under",
            fill=skin[0],
            ellipse=[*_point((cx + offset[0], cy + offset[1])), rx, ry],
        )
    for one in brow_boxes:  # the ellipses leave the corners of a lifted box see-through
        add("head", "under", fill=skin[0], polygon=one)
    skips = [
        *({"polygon": one, "fills": [*colours["brows"], *colours["face"]]} for one in brow_boxes),
        {"polygon": eye_box, "fills": [*colours["face"], WHITE]},
        {"polygon": mouth_box, "fills": colours["face"]},
    ]
    head_polygon = [[left, top], [right, top], [right, bottom], [left, bottom]]
    add("head", "cut", polygon=head_polygon, fills=head_fills, skip=skips)
    add(
        "hair_back",
        "under",
        fill=skin[0],
        ellipse=[NECK[0], round(eye_y, 1), round(62 * face, 1), round(70 * face, 1)],
    )
    if not drawn_eyes:
        add("eyes_open", "cut", polygon=eye_box, fills=[*colours["face"], WHITE])
    for one in brow_boxes:
        add("brows_neutral", "cut", polygon=one, fills=colours["brows"])
    brow, lip, dark, inside = (colours[key] for key in ("brow", "lip", "dark", "mouth_inside"))

    def line(part, fill, points, width_, place):
        add(
            part,
            "over",
            fill=fill,
            line=[place(*one) for one in points],
            width=round(width_ * face, 1),
        )

    for cx in (467, 553):
        if drawn_eyes:  # for a trace that lost an eye
            radii = [round(9 * face, 1), round(10 * face, 1)]
            add("eyes_open", "over", fill=dark, ellipse=[*on_eyes(cx, 235), *radii])
        line("eyes_closed", dark, [(cx - 17, 233), (cx, 242), (cx + 17, 233)], 5, on_eyes)
        add(
            "eyes_wide",
            "over",
            fill=WHITE,
            ellipse=[*on_eyes(cx, 234), round(17 * face, 1), round(15 * face, 1)],
        )
        add(
            "eyes_wide",
            "over",
            fill=dark,
            ellipse=[*on_eyes(cx, 235), round(8 * face, 1), round(8 * face, 1)],
        )
        add(
            "eyes_narrow",
            "over",
            fill=dark,
            ellipse=[*on_eyes(cx, 238), round(9 * face, 1), round(5 * face, 1)],
        )
        line("eyes_narrow", dark, [(cx - 17, 231), (cx + 17, 231)], 5, on_eyes)
    for name, pair in {
        "brows_raised": (
            [(446, 192), (465, 183), (485, 189)],
            [(535, 189), (555, 183), (574, 192)],
        ),
        "brows_angry": ([(445, 188), (485, 205)], [(535, 205), (575, 188)]),
        "brows_sad": ([(446, 203), (485, 187)], [(535, 187), (574, 203)]),
        "brows_skew": ([(446, 189), (466, 182), (486, 190)], [(534, 203), (574, 200)]),
    }.items():
        for points in pair:
            line(name, brow, points, 7, on_brows)
    add(
        "mouth_open",
        "over",
        fill=inside,
        ellipse=[*on_mouth(510, 296), round(15 * face, 1), round(10 * face, 1)],
    )
    for name, points in {
        "mouth_wide": [(484, 289), (536, 289), (530, 303), (510, 310), (490, 303)],
        "mouth_smile": [(480, 287), (510, 292), (540, 287), (530, 304), (510, 310), (490, 304)],
        "mouth_sneer": [
            (486, 300),
            (496, 293),
            (512, 293),
            (536, 282),
            (533, 297),
            (516, 303),
            (500, 304),
        ],
    }.items():
        add(name, "over", fill=inside, polygon=[on_mouth(*one) for one in points])
    for name, points in {
        "mouth_wide": [(488, 290), (532, 290), (530, 296), (490, 296)],
        "mouth_smile": [(486, 289), (510, 294), (534, 289), (529, 297), (510, 301), (491, 297)],
        "mouth_sneer": [(510, 295), (532, 286), (531, 292), (511, 299)],
    }.items():
        add(name, "over", fill=WHITE, polygon=[on_mouth(*one) for one in points])
    line(
        "mouth_frown",
        lip,
        [(489, 303), (498, 295), (510, 292), (522, 295), (531, 303)],
        7,
        on_mouth,
    )
    # drawn, not traced: a faint traced lip line is lost, or hides under a moustache
    line("mouth_closed", lip, [(496, 295), (510, 298), (524, 295)], 7, on_mouth)
    line("mouth_side", lip, [(503, 298), (532, 293)], 7, on_mouth)

    # the torso follows the body's own sides, so nothing of a sleeve stays behind when an arm moves
    def side_points(side: str, out: int) -> list[list[float]]:
        shoulder = moved(f"shoulder_{side}")
        r = width * 0.75  # the outline turns round the shoulder joint, so no step shows there
        turn = ((0.0, -1.0), (0.5, -0.87), (0.87, -0.5), (1.0, 0.0), (0.7, 0.7))
        cap = [_point((shoulder[0] + out * x * r, shoulder[1] + y * r)) for x, y in turn]
        body = [_point((x + offset[0] + out * 3, y + offset[1])) for x, y in marks[f"side_{side}"]]
        return [*cap, *body]

    right_side, left_side = side_points("right", -1), side_points("left", 1)
    torso_polygon = [
        [NECK[0] - 42, NECK[1] + 2],
        [NECK[0] + 42, NECK[1] + 2],
        *left_side,
        *reversed(right_side),
    ]
    scale = width / 40
    for side in ("right", "left"):
        shoulder, elbow, wrist = (
            moved(f"{part}_{side}") for part in ("shoulder", "elbow", "wrist")
        )
        past = (wrist[0] + (wrist[0] - elbow[0]) * 1.3, wrist[1] + (wrist[1] - elbow[1]) * 1.3)
        # rounded joints (ADR 0041): the elbow and wrist are as wide as the sleeve there
        sleeve = colours["top"]
        joints[f"shoulder_{side}"] = {"at": _point(shoulder), "radius": round(width * 0.75, 1)}
        joints[f"elbow_{side}"] = {"at": _point(elbow), "toward": _point(wrist), "fills": sleeve}
        joints[f"wrist_{side}"] = {"at": _point(wrist), "toward": _point(elbow), "fills": sleeve}
        limbs[f"arm_{side}"] = {
            "from": f"shoulder_{side}",
            "to": f"elbow_{side}",
            "drawn": True,
            "fill": sleeve[0],
        }
        limbs[f"forearm_{side}"] = {
            "from": f"elbow_{side}",
            "to": f"wrist_{side}",
            "flat": True,
            "drawn": True,
            "fill": sleeve[0],
        }
        for state in ("open", "fist", "point"):
            limbs[f"hand_{side}_{state}"] = {
                "from": f"wrist_{side}",
                "toward": _point(past),
                "tuck": True,
                "fill": skin[0],
            }
        upper = _quad(shoulder, elbow, width * 1.6, beyond=8, before=12)
        add(
            f"arm_{side}",
            "cut",
            polygon=upper,
            fills=colours["top"],
            skip=[{"polygon": torso_polygon}],
        )
        lower = _quad(elbow, wrist, width * 1.55, beyond=5)
        add(f"forearm_{side}", "cut", polygon=lower, fills=colours["top"])
        hand = _quad(wrist, past, width * 2.6, before=5)
        add(f"hand_{side}_open", "cut", polygon=hand, fills=skin)
        dx, dy = wrist[0] - elbow[0], wrist[1] - elbow[1]
        length = math.hypot(dx, dy)
        dx, dy = dx / length, dy / length
        out = -1 if side == "right" else 1
        # across the arm, pointing to the right of the page
        nx, ny = (dy, -dx) if dy >= 0 else (-dy, dx)

        def at(along, across, wrist=wrist, dx=dx, dy=dy, nx=nx, ny=ny):
            return _point(
                (
                    wrist[0] + (dx * along + nx * across) * scale,
                    wrist[1] + (dy * along + ny * across) * scale,
                )
            )

        for state in ("fist", "point"):
            add(
                f"hand_{side}_{state}",
                "over",
                fill=skin[0],
                polygon=[at(-8, -20), at(-8, 20), at(22, 28), at(22, -28)],
            )
        add(
            f"hand_{side}_fist",
            "over",
            fill=skin[0],
            ellipse=[*at(36, 0), round(30 * scale, 1), round(30 * scale, 1)],
        )
        add(
            f"hand_{side}_fist",
            "over",
            fill=skin[0],
            line=[at(22, 26 * out), at(46, 28 * out)],
            width=round(19 * scale, 1),
        )
        add(
            f"hand_{side}_point",
            "over",
            fill=skin[0],
            ellipse=[*at(28, 0), round(26 * scale, 1), round(26 * scale, 1)],
        )
        add(
            f"hand_{side}_point",
            "over",
            fill=skin[0],
            line=[at(32, -11 * out), at(96, -11 * out)],
            width=round(16 * scale, 1),
        )
        add(
            f"hand_{side}_point",
            "over",
            fill=skin[0],
            line=[at(16, 20 * out), at(40, 31 * out)],
            width=round(15 * scale, 1),
        )

    hem = marks["hem"] + offset[1]
    for side in ("right", "left"):
        add(
            "torso",
            "under",
            fill=colours["top"][0],
            ellipse=[*_point(moved(f"shoulder_{side}")), width * 0.75, width * 0.75],
        )
    # under the traced body, so that no seam of the trace shows the ground through
    body = [right_side[0], *left_side, *reversed(right_side[1:])]  # from the shoulders down
    add("torso", "under", fill=colours["top"][0], polygon=body)
    add("torso", "under", fill=skin[0], polygon=box(NECK[0], NECK[1] + 14, 24, 36))
    add(
        "torso",
        "cut",
        polygon=torso_polygon,
        fills=[*colours["top"], *skin, *colours["legs"]],
        skip=[{"polygon": head_polygon, "fills": hair}],
    )

    centre = (moved("hip_right")[0] + moved("hip_left")[0]) / 2
    for side, x0, x1 in (("right", centre - 190, centre), ("left", centre, centre + 190)):
        hip, knee, ankle = (moved(f"{part}_{side}") for part in ("hip", "knee", "ankle"))

        def band(y0, y1, x0=x0, x1=x1):
            return [_point(one) for one in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]

        trousers = colours["legs"]
        joints[f"hip_{side}"] = {"at": _point(hip), "radius": round(width * 0.8, 1)}
        joints[f"knee_{side}"] = {"at": _point(knee), "toward": _point(ankle), "fills": trousers}
        limbs[f"leg_upper_{side}"] = {
            "from": f"hip_{side}",
            "to": f"knee_{side}",
            "keep": True,
            "fill": trousers[0],
        }
        limbs[f"leg_lower_{side}"] = {
            "from": f"knee_{side}",
            "toward": _point(ankle),
            "fill": trousers[0],
        }
        add(  # behind the top's lower edge, so no gap shows between it and the trousers
            f"leg_upper_{side}",
            "under",
            fill=trousers[0],
            polygon=_quad((hip[0], hem - 14), (hip[0], hem + 14), width * 0.8),
        )
        add(f"leg_upper_{side}", "cut", polygon=band(hem - 6, knee[1] + 14), fills=colours["legs"])
        add(
            f"leg_lower_{side}",
            "cut",
            polygon=band(knee[1] - 12, ankle[1] + 14),
            fills=colours["legs"],
        )
        add(
            f"leg_lower_{side}",
            "under",
            fill=trousers[0],
            polygon=_quad(
                (ankle[0], ankle[1] - 20),
                (ankle[0], ankle[1] + 45),
                marks.get("ankle_half", width * 0.4),
            ),
        )
        add(f"foot_{side}", "cut", polygon=band(ankle[1] - 14, 1536), fills=colours["shoes"])

    parts: dict[str, dict] = {}

    def part(name, pivot, z, parent=None, swap=None, rest=True):
        parts[name] = {"pivot": _point(pivot), "z": z, "rest": rest, "parent": parent, "swap": swap}

    part("hair_back", NECK, 5, "head")
    for side in ("right", "left"):
        part(f"leg_upper_{side}", moved(f"hip_{side}"), 10, "torso")
        part(f"leg_lower_{side}", moved(f"knee_{side}"), 11, f"leg_upper_{side}")
        part(f"foot_{side}", moved(f"ankle_{side}"), 12, f"leg_lower_{side}")
    part("torso", (NECK[0], hem - 40), 20)
    for side in ("right", "left"):
        part(f"arm_{side}", moved(f"shoulder_{side}"), 30, "torso")
        part(f"forearm_{side}", moved(f"elbow_{side}"), 32, f"arm_{side}")
        for state in ("open", "fist", "point"):
            part(
                f"hand_{side}_{state}",
                moved(f"wrist_{side}"),
                31,  # under the sleeve, which hides the wrist's round end
                f"forearm_{side}",
                f"hand_{side}",
                state == "open",
            )
    part("head", NECK, 40, "torso")
    for group in ("eyes", "brows", "mouth"):
        for index, name in enumerate(POSABLE_SWAPS[group]):
            part(name, NECK, 50, "head", group, index == 0)
    return cuts, parts, offset, joints, limbs


def _toml(value) -> str:
    if isinstance(value, bool):
        return str(value).lower()
    if isinstance(value, str):
        return f'"{value}"'
    if isinstance(value, dict):
        return "{ " + ", ".join(f"{key} = {_toml(one)}" for key, one in value.items()) + " }"
    if isinstance(value, (list, tuple)):
        return "[" + ", ".join(_toml(one) for one in value) + "]"
    return f"{value:g}"


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("landmarks", type=Path)
    parser.add_argument("folder", type=Path)
    arguments = parser.parse_args()
    marks = tomllib.loads(arguments.landmarks.read_text(encoding="utf-8"))
    cuts, parts, offset, joints, limbs = plan(marks)
    colours = marks["colours"]
    palette = sorted(
        {WHITE}
        | {
            colour
            for value in colours.values()
            for colour in ([value] if isinstance(value, str) else value)
        }
    )
    text = f"scale = 0.5\noffset = {_toml(offset)}\n"
    for name, joint in joints.items():
        text += f"\n[joints.{name}]\n"
        text += "".join(f"{key} = {_toml(value)}\n" for key, value in joint.items())
    for name in dict.fromkeys([*cuts, *limbs]):
        text += f"\n[parts.{name}]\n"
        if name in limbs:
            text += f"limb = {_toml(limbs[name])}\n"
        if name in ROUNDED_PARTS:
            text += f"round = {ROUND_RADIUS}\n"
        for kind, entry in cuts.get(name, []):
            text += f"\n[[parts.{name}.{kind}]]\n"
            text += "".join(f"{key} = {_toml(value)}\n" for key, value in entry.items())
    reference = arguments.folder / "reference"
    reference.mkdir(parents=True, exist_ok=True)
    (reference / "cuts.toml").write_text(text, encoding="utf-8", newline="\n")
    rig = (
        f'id = "{marks["id"]}"\nname = "{marks["id"]}"\nname_source = "owner"\n'
        f"viewbox = [0, 0, 1024, 1536]\npalette = {_toml(palette)}\n"
    )
    for name, spec in parts.items():
        rig += f"\n[parts.{name}]\n"
        rig += "".join(
            f"{key} = {_toml(value)}\n" for key, value in spec.items() if value is not None
        )
    (arguments.folder / "rig.toml").write_text(rig, encoding="utf-8", newline="\n")
    print(f"wrote {reference / 'cuts.toml'} and rig.toml; offset {offset}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError) as error:
        raise SystemExit(f"Error: {error}") from error
