"""Draws one posed figure from the rig's SVG parts (ADR 0018).

The factory's part files hold only `path` elements with `M`, `L`, `Z` and a fill colour. Anything
else is refused: an SVG is a file from outside, and XML features can be abused. The rig passed the
licence gate before it gets here.
"""

import re
import xml.etree.ElementTree as ElementTree
from functools import lru_cache
from pathlib import Path

from PIL import Image

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.character_pose import Matrix
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.figure import figure_parts, framed_viewbox
from kdp_longform.infrastructure.pymupdf_rasteriser import rasterise_svg

SVG = "{http://www.w3.org/2000/svg}"
NUMBER = r"-?\d+(?:\.\d+)?"
PATH_DATA = re.compile(rf"(?:[MLZ ,]|{NUMBER})+")
POINT = re.compile(rf"({NUMBER})[ ,]+({NUMBER})")
FILL = re.compile(r"#[0-9A-Fa-f]{6}")
MAX_PART_BYTES = 4_000_000


def read_paths(source: bytes, name: str) -> list[tuple[str, str]]:
    """(path data, fill in upper case) of every shape, in file order."""
    if len(source) > MAX_PART_BYTES or b"<!" in source:
        raise PlanError(f"{name}: too large, or it has a DTD or a comment")
    try:
        root = ElementTree.fromstring(source)
    except ElementTree.ParseError as error:
        raise PlanError(f"{name}: not an SVG file") from error
    if root.tag != f"{SVG}svg":
        raise PlanError(f"{name}: not an SVG file")
    shapes = []
    for element in root:
        data, fill = element.get("d", ""), element.get("fill", "")
        if (
            element.tag != f"{SVG}path"
            or len(element)
            or set(element.attrib) != {"d", "fill"}
            or PATH_DATA.fullmatch(data) is None
            or FILL.fullmatch(fill) is None
        ):
            raise PlanError(f"{name}: only paths of M, L and Z with a fill colour are drawn")
        shapes.append((data, fill.upper()))
    return shapes


def moved(data: str, matrix: Matrix) -> str:
    """The path data with every point moved by `matrix`."""
    a, b, c, d, e, f = matrix

    def apply(match: re.Match[str]) -> str:
        x, y = float(match.group(1)), float(match.group(2))
        return f"{a * x + c * y + e:.2f} {b * x + d * y + f:.2f}"

    return POINT.sub(apply, data)


@lru_cache(maxsize=512)
def _part_paths(file: Path, name: str, changed_ns: int) -> tuple:
    """The checked paths of one part file. A clue scene draws the same parts in many states."""
    return tuple(read_paths(file.read_bytes(), name))


def figure_svg(rig: CharacterRig, pose: str, expression: str | None = None, **motion) -> bytes:
    """One SVG of the figure, with the side margins in its viewbox. `motion` holds the
    keyword values of `figure_parts`."""
    try:
        drawn = figure_parts(rig.character, pose, expression, **motion)
    except ValueError as error:
        raise PlanError(str(error)) from error
    x, y, width, height = framed_viewbox(rig.character)
    shapes = []
    connector = rig.connector
    for item in drawn:
        if connector and item.part.name == connector.under:
            data = moved(connector.path_data(), item.matrix)
            shapes.append(f'<path d="{data}" fill="{connector.fill}"/>')
        # Always the part's own path: a suspect can take parts from two kit folders.
        file = Path(rig.book_folder) / item.part.path
        colours = dict(item.part.recolour)
        for data, fill in _part_paths(file, item.part.path, file.stat().st_mtime_ns):
            drawn_fill = colours.get(fill, fill)
            shapes.append(f'<path d="{moved(data, item.matrix)}" fill="{drawn_fill}"/>')
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x:g} {y:g} {width:g} {height:g}">'
        + "".join(shapes)
        + "</svg>"
    ).encode()


def draw_figure(
    rig: CharacterRig, pose: str, expression: str | None, height_px: int, **motion
) -> Image.Image:
    """The figure on a transparent ground, `height_px` tall for the whole viewbox, uncropped."""
    _x, _y, width, height = framed_viewbox(rig.character)
    size = (round(width * height_px / height), height_px)
    return rasterise_svg(figure_svg(rig, pose, expression, **motion), size)
