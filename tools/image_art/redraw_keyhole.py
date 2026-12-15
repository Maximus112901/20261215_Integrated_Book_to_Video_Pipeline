"""Hand redraw of the keyhole drafts (seeds 701 to 704) as flat paths, 1024 x 1536 (ADR 0028).

The auto trace broke up the keyhole, so Claude Code drew it by hand over the drafts: one street
scene in three surrounds, "arch", "shape" (a keyhole outline) and "plate" (a lock plate over the
whole lower part). The colours are the Teal palette of the colour-palette skill.

Usage, from the repository root:
  uv run --no-project python tools/image_art/redraw_keyhole.py <out folder>
"""

import sys
from pathlib import Path

CREAM, YELLOW, DARK, INK = "#FFF6E0", "#FFC93C", "#0B2E33", "#1B1B1E"
RED, MAROON = "#E4572E", "#8E1B3A"
CX = 512
BOTTOM = 1420
FLOOR = 1190  # where the street meets the far wall
LIFT = 60  # moves the drawing up, clear of the author line of the full cover


def path(outline, fill):
    return f'<path d="{outline}" fill="{fill}"/>'


def poly(points, fill):
    return path("M" + " L".join(f"{across:.0f} {down:.0f}" for across, down in points) + " Z", fill)


def circle(centre_x, centre_y, radius, fill):
    arc = f"a{radius} {radius} 0 1 0"
    return path(
        f"M{centre_x - radius} {centre_y} {arc} {2 * radius} 0 {arc} {-2 * radius} 0 Z", fill
    )


# The keyhole opening: a round head and a flaring slot.
HEAD_Y, HEAD_R = 950, 142
NECK_Y, NECK_HALF, FOOT_HALF = 1062, 88, 196
OPENING = (
    f"M{CX - NECK_HALF} {NECK_Y} C{CX - 122} 1034 {CX - HEAD_R} 995 {CX - HEAD_R} {HEAD_Y} "
    f"A{HEAD_R} {HEAD_R} 0 1 1 {CX + HEAD_R} {HEAD_Y} "
    f"C{CX + HEAD_R} 995 {CX + 122} 1034 {CX + NECK_HALF} {NECK_Y} "
    f"L{CX + FOOT_HALF} {BOTTOM} L{CX - FOOT_HALF} {BOTTOM} Z"
)


def half_width(height):
    """Half the slot's width at this height."""
    return NECK_HALF + (FOOT_HALF - NECK_HALF) * (height - NECK_Y) / (BOTTOM - NECK_Y)


def street():
    left, right = CX - half_width(FLOOR), CX + half_width(FLOOR)
    shapes = [
        poly(
            [(left, FLOOR), (right, FLOOR), (CX + FOOT_HALF, BOTTOM), (CX - FOOT_HALF, BOTTOM)], INK
        )
    ]
    top, row, height = FLOOR + 6, 0, 13
    while top + height < BOTTOM - 4:
        stone = height * 2.7
        across = CX - half_width(top) - (stone / 2 if row % 2 else 0)
        while across < CX + half_width(top):
            edges = []
            for edge_y, start, end in (
                (top, across + 4, across + stone - 4),
                (top + height, across + 1, across + stone - 1),
            ):
                limit = half_width(edge_y) - 5
                edges.append((edge_y, max(start, CX - limit), min(end, CX + limit)))
            (upper, upper_left, upper_right), (lower, lower_left, lower_right) = edges
            if upper_right - upper_left > 8 and lower_right - lower_left > 8:
                corners = [
                    (upper_left, upper),
                    (upper_right, upper),
                    (lower_right, lower),
                    (lower_left, lower),
                ]
                shapes.append(poly(corners, YELLOW))
            across += stone
        top += height + 6
        height += 3
        row += 1
    return shapes


def lamp():
    post_x = 464
    return [
        circle(post_x, 1002, 62, RED),
        circle(post_x, 1002, 45, YELLOW),
        poly([(post_x - 6, 1028), (post_x + 6, 1028), (post_x + 8, 1196), (post_x - 8, 1196)], INK),
        poly(
            [(post_x - 17, 1196), (post_x + 17, 1196), (post_x + 21, 1214), (post_x - 21, 1214)],
            INK,
        ),
        poly(
            [(post_x - 31, 975), (post_x + 31, 975), (post_x + 20, 1032), (post_x - 20, 1032)],
            CREAM,
        ),
        poly([(post_x - 38, 976), (post_x - 18, 955), (post_x + 18, 955), (post_x + 38, 976)], INK),
        circle(post_x, 951, 7, INK),
        poly(
            [(post_x - 22, 1030), (post_x + 22, 1030), (post_x + 18, 1039), (post_x - 18, 1039)],
            INK,
        ),
    ]


def figure():
    walker_x = 552
    return [
        # the red shadow is the clue
        path(
            f"M{walker_x - 20} 1330 L{walker_x + 24} 1330 "
            f"C{walker_x + 44} 1352 {walker_x + 82} 1372 {walker_x + 96} 1420 "
            f"L{walker_x + 12} 1420 "
            f"C{walker_x + 14} 1390 {walker_x - 6} 1362 {walker_x - 20} 1330 Z",
            RED,
        ),
        # legs
        poly(
            [
                (walker_x - 18, 1280),
                (walker_x - 5, 1280),
                (walker_x - 7, 1330),
                (walker_x - 22, 1332),
            ],
            INK,
        ),
        poly(
            [
                (walker_x + 6, 1280),
                (walker_x + 19, 1280),
                (walker_x + 24, 1332),
                (walker_x + 9, 1330),
            ],
            INK,
        ),
        # long coat
        path(
            f"M{walker_x - 17} 1146 "
            f"C{walker_x - 34} 1152 {walker_x - 36} 1178 {walker_x - 34} 1204 "
            f"L{walker_x - 45} 1292 "
            f"C{walker_x - 15} 1302 {walker_x + 18} 1302 {walker_x + 47} 1291 "
            f"L{walker_x + 32} 1200 "
            f"C{walker_x + 34} 1172 {walker_x + 30} 1152 {walker_x + 16} 1146 Z",
            INK,
        ),
        # head, turned-up collar and brimmed hat
        circle(walker_x, 1133, 16, INK),
        poly(
            [
                (walker_x - 20, 1148),
                (walker_x - 11, 1134),
                (walker_x + 11, 1134),
                (walker_x + 20, 1148),
            ],
            INK,
        ),
        poly(
            [
                (walker_x - 18, 1121),
                (walker_x - 14, 1098),
                (walker_x + 14, 1096),
                (walker_x + 19, 1120),
            ],
            INK,
        ),
        path(
            f"M{walker_x - 37} 1124 "
            f"C{walker_x - 20} 1114 {walker_x + 20} 1113 {walker_x + 38} 1121 "
            f"C{walker_x + 22} 1128 {walker_x - 18} 1130 {walker_x - 37} 1124 Z",
            INK,
        ),
    ]


def scene():
    wall_left = CX - 4
    inside = [
        path(OPENING, DARK),
        # the lit house wall on the right of the street
        path(
            f"M{wall_left} {HEAD_Y - HEAD_R} A{HEAD_R} {HEAD_R} 0 0 1 {CX + HEAD_R} {HEAD_Y} "
            f"C{CX + HEAD_R} 995 {CX + 122} 1034 {CX + NECK_HALF} {NECK_Y} "
            f"L{CX + half_width(FLOOR):.0f} {FLOOR} L{wall_left} {FLOOR} Z",
            MAROON,
        ),
    ]
    return inside + street() + lamp() + figure()


def arch_frame():
    """Seed 701 and 703: a yellow arched surround, free on the field."""
    return path(
        f"M{CX - 252} {BOTTOM} L{CX - 226} 945 C{CX - 226} 806 {CX - 125} 714 {CX} 714 "
        f"C{CX + 125} 714 {CX + 226} 806 {CX + 226} 945 L{CX + 252} {BOTTOM} Z",
        YELLOW,
    )


def plate_frame():
    """Seed 704: a yellow lock plate across the whole lower part."""
    return path("M-20 700 L1044 700 L1044 1556 L-20 1556 Z", YELLOW)


def scutcheon_frame():
    """A round-shouldered keyhole outline that follows the opening itself."""
    head, foot = HEAD_R + 54, FOOT_HALF + 54
    return path(
        f"M{CX - 138} 1085 C{CX - 178} 1050 {CX - head} 1010 {CX - head} {HEAD_Y} "
        f"A{head} {head} 0 1 1 {CX + head} {HEAD_Y} "
        f"C{CX + head} 1010 {CX + 178} 1050 {CX + 138} 1085 "
        f"L{CX + foot} {BOTTOM} L{CX - foot} {BOTTOM} Z",
        YELLOW,
    )


def lifted(shapes):
    return [f'<g transform="translate(0 {-LIFT})">', *shapes, "</g>"]


def write(folder, name, shapes):
    body = "\n".join(shapes)
    # Anchored at the bottom: the cover's art box is a little taller than this picture.
    (folder / f"{name}.full.svg").write_text(
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1024 1536" '
        f'preserveAspectRatio="xMidYMax slice">\n{body}\n</svg>\n',
        encoding="utf-8",
        newline="\n",
    )


def main():
    if len(sys.argv) != 2:
        sys.exit("Usage: redraw_keyhole.py <out folder>")
    folder = Path(sys.argv[1])
    folder.mkdir(parents=True, exist_ok=True)
    drawings = {
        "arch": lifted([arch_frame(), *scene()]),
        "shape": lifted([scutcheon_frame(), *scene()]),
        # The plate stays where it is: it runs to the foot of the cover, under the author ground.
        "plate": [plate_frame(), *lifted(scene())],
    }
    for name, shapes in drawings.items():
        write(folder, f"keyhole_{name}", shapes)
    print(f"Wrote {len(drawings)} drawings to {folder}")


if __name__ == "__main__":
    main()
