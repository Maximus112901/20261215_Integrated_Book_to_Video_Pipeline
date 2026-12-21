"""SVG path builders. Flat fills only: the rigs have no outlines, strokes or gradients."""

import math

from .skeleton import Point


def number(value: float) -> str:
    return f"{value:.1f}".rstrip("0").rstrip(".")


def capsule(start: Point, end: Point, start_radius: float, end_radius: float) -> str:
    """A tapered limb outline with a round cap at each end, so a bend never shows a gap."""
    dx, dy = end[0] - start[0], end[1] - start[1]
    length = math.hypot(dx, dy) or 1.0
    normal = (-dy / length, dx / length)
    points = [
        (start[0] + normal[0] * start_radius, start[1] + normal[1] * start_radius),
        (end[0] + normal[0] * end_radius, end[1] + normal[1] * end_radius),
        (end[0] - normal[0] * end_radius, end[1] - normal[1] * end_radius),
        (start[0] - normal[0] * start_radius, start[1] - normal[1] * start_radius),
    ]
    first, second, third, fourth = (f"{number(x)} {number(y)}" for x, y in points)
    return (
        f"M{first} L{second} A{number(end_radius)} {number(end_radius)} 0 0 0 {third} "
        f"L{fourth} A{number(start_radius)} {number(start_radius)} 0 0 0 {first} Z"
    )


def ellipse(centre: Point, radius_x: float, radius_y: float, fill: str) -> str:
    return (
        f'<ellipse cx="{number(centre[0])}" cy="{number(centre[1])}" '
        f'rx="{number(radius_x)}" ry="{number(radius_y)}" fill="{fill}"/>'
    )


def path(data: str, fill: str) -> str:
    return f'<path d="{data}" fill="{fill}"/>'


def polygon(points: list[Point], fill: str) -> str:
    data = "M" + " L".join(f"{number(x)} {number(y)}" for x, y in points) + " Z"
    return path(data, fill)


def darken(colour: str, factor: float) -> str:
    """A #RRGGBB colour scaled toward black. Far limbs of a side view use it."""
    channels = (int(colour[index : index + 2], 16) for index in (1, 3, 5))
    return "#" + "".join(f"{round(channel * factor):02x}" for channel in channels)


def moved(svg: str, about_x: float, to_x: float, scale_x: float = 1.0) -> str:
    """Slide a drawing sideways and narrow it about `about_x`: a face turned from the viewer."""
    return (
        f'<g transform="translate({number(to_x)} 0) scale({scale_x:g} 1) '
        f'translate({number(-about_x)} 0)">{svg}</g>'
    )


def lighten(colour: str, amount: float) -> str:
    """A #RRGGBB colour mixed toward white. A bag flap uses it."""
    channels = (int(colour[index : index + 2], 16) for index in (1, 3, 5))
    return "#" + "".join(f"{round(channel + (255 - channel) * amount):02x}" for channel in channels)
