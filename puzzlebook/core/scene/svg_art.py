"""Draws traced grey art with ReportLab vectors (ADR 0024).

Not an SVG renderer: it reads only what the tracer writes (paths of absolute M, L, C and Z, a grey
fill and a translate). Anything else raises while the art is loaded, so a build never prints a
picture with a part silently missing.
"""

import re
import xml.etree.ElementTree as ElementTree
from dataclasses import dataclass

from reportlab.pdfgen.canvas import FILL_NON_ZERO, Canvas

SVG_NAMESPACE = "http://www.w3.org/2000/svg"
SVG = f"{{{SVG_NAMESPACE}}}"
ROOT_ATTRIBUTES = frozenset({"viewBox", "width", "height", "preserveAspectRatio"})
PATH_ATTRIBUTES = frozenset({"d", "fill", "transform"})
ARGUMENT_COUNTS = {"M": 2, "L": 2, "C": 6, "Z": 0}
NUMBER = r"-?(?:\d+(?:\.\d+)?|\.\d+)"
TOKEN = re.compile(rf"(?P<command>[A-Za-z])|(?P<number>{NUMBER})|(?P<gap>[\s,]+)|(?P<other>.)")
TRANSLATE = re.compile(rf"\s*translate\(\s*({NUMBER})(?:[\s,]+({NUMBER}))?\s*\)\s*")
HEX_GREY = re.compile(r"#([0-9A-Fa-f]{2})\1\1")
# The tracer smooths each shape's edge on its own, so neighbours leave slivers of the ground
# showing between them. A line in each shape's own fill, drawn under all the fills, closes them
# without changing a visible shape. In the traced image's pixels; half of it reaches past an edge.
# A width of 2 still left unpainted pixels in some scenes.
SEAM_FILL = 3
# A run of paths exactly as the tracer writes them. Hand-drawn cover shapes must not match: their
# units are far larger than a traced image's pixels.
TRACED_PATH = re.compile(
    r'<path d="M0 0 [MCLZ0-9\s.\-]*" fill="(#[0-9A-Fa-f]{6})" '
    rf'transform="translate\({NUMBER},{NUMBER}\)"\s*/>'
)
TRACED_RUN = re.compile(rf"(?:{TRACED_PATH.pattern}\s*)+")

Segment = tuple[str, tuple[float, ...]]


class SvgArtError(ValueError):
    """The art holds something this renderer does not draw."""


@dataclass(frozen=True)
class ArtShape:
    gray: float  # 0 black to 1 white
    segments: tuple[Segment, ...]  # in the file's coordinates (y down), translate already applied


@dataclass(frozen=True)
class VectorArt:
    shapes: tuple[ArtShape, ...]
    # The box around every point of every shape, control points included, so the object fills the
    # space it is given however much empty ground the traced image had around it.
    left: float
    top: float
    width: float
    height: float

    @property
    def aspect(self) -> float:
        return self.width / self.height

    def draw(self, canvas: Canvas, width: float, height: float) -> None:
        """Fits the art, undistorted, into a width x height box centred on the origin."""
        scale = min(width / self.width, height / self.height)
        canvas.saveState()
        canvas.transform(
            scale,
            0,
            0,
            -scale,  # SVG counts y downwards
            -(self.left + self.width / 2) * scale,
            (self.top + self.height / 2) * scale,
        )
        paths = []
        for shape in self.shapes:
            path = canvas.beginPath()
            for command, values in shape.segments:
                if command == "M":
                    path.moveTo(*values)
                elif command == "L":
                    path.lineTo(*values)
                elif command == "C":
                    path.curveTo(*values)
                else:
                    path.close()
            paths.append((shape.gray, path))
        # The seam lines go down first, so every fill lies on top of them.
        canvas.setLineWidth(SEAM_FILL)
        canvas.setLineJoin(1)  # a mitred join would grow spikes at sharp traced corners
        for gray, path in paths:
            canvas.setStrokeGray(gray)
            canvas.drawPath(path, stroke=1, fill=0)
        for gray, path in paths:
            canvas.setFillGray(gray)
            # SVG fills by the nonzero rule; ReportLab's default is even-odd.
            canvas.drawPath(path, stroke=0, fill=1, fillMode=FILL_NON_ZERO)
        canvas.restoreState()


def _seam_line(match: re.Match[str]) -> str:
    line = f' stroke="{match[1]}" stroke-width="{SEAM_FILL}" stroke-linejoin="round"/>'
    return match[0].removesuffix("/>") + line


def fill_seams(svg: str) -> str:
    """The same seam lines for traced paths inlined in a cover: a lined copy of each run of
    them goes under the run. Other shapes are left alone."""
    return TRACED_RUN.sub(lambda run: TRACED_PATH.sub(_seam_line, run[0]) + run[0], svg)


def _segments(data: str, shift_x: float, shift_y: float) -> tuple[Segment, ...]:
    commands: list[tuple[str, list[float]]] = []
    for match in TOKEN.finditer(data):
        kind = match.lastgroup
        if kind == "gap":
            continue
        if kind == "command":
            commands.append((match.group(), []))
        elif kind == "number" and commands:
            commands[-1][1].append(float(match.group()))
        else:
            raise SvgArtError(f"Unreadable path data at {match.group()!r}")
    if not commands:
        raise SvgArtError("A path has no data")
    segments = []
    open_path = False
    for command, values in commands:
        if command not in ARGUMENT_COUNTS:
            raise SvgArtError(
                f"Path command {command!r} is not drawn; only {', '.join(ARGUMENT_COUNTS)}"
            )
        if len(values) != ARGUMENT_COUNTS[command]:
            raise SvgArtError(
                f"Path command {command} takes {ARGUMENT_COUNTS[command]} numbers, "
                f"not {len(values)}"
            )
        if command != "M" and not open_path:
            raise SvgArtError(f"Path command {command} needs an M before it")
        open_path = command != "Z"
        shifted = tuple(
            value + (shift_y if index % 2 else shift_x) for index, value in enumerate(values)
        )
        segments.append((command, shifted))
    return tuple(segments)


def _shape(element: ElementTree.Element) -> ArtShape:
    if element.tag != f"{SVG}path" or len(element):
        raise SvgArtError(f"Only <path> shapes are drawn, not <{element.tag.rpartition('}')[2]}>")
    unknown = set(element.attrib) - PATH_ATTRIBUTES
    if unknown:
        raise SvgArtError(f"Path attributes not drawn: {', '.join(sorted(unknown))}")
    fill = element.attrib.get("fill", "")
    grey = HEX_GREY.fullmatch(fill)
    if not grey:
        raise SvgArtError(f"Every path needs a grey #RRGGBB fill, not {fill!r}")
    shift_x = shift_y = 0.0
    if "transform" in element.attrib:
        move = TRANSLATE.fullmatch(element.attrib["transform"])
        if not move:
            raise SvgArtError(f"Only translate is drawn, not {element.attrib['transform']!r}")
        shift_x, shift_y = float(move.group(1)), float(move.group(2) or 0)
    segments = _segments(element.attrib.get("d", ""), shift_x, shift_y)
    return ArtShape(int(grey.group(1), 16) / 255, segments)


def parse_art(svg: str) -> VectorArt:
    """`svg` has already passed the design folder's SVG check."""
    root = ElementTree.fromstring(svg)
    if root.tag != f"{SVG}svg":
        raise SvgArtError("The art file must have <svg> as its root element")
    unknown = set(root.attrib) - ROOT_ATTRIBUTES
    if unknown:
        raise SvgArtError(f"<svg> attributes not drawn: {', '.join(sorted(unknown))}")
    ratio = root.attrib.get("preserveAspectRatio", "xMidYMid meet")
    if ratio != "xMidYMid meet":
        raise SvgArtError(f"preserveAspectRatio {ratio!r} is not drawn")
    shapes = tuple(_shape(element) for element in root)
    values = [segment_values for shape in shapes for _, segment_values in shape.segments]
    x_values = [value for group in values for value in group[0::2]]
    y_values = [value for group in values for value in group[1::2]]
    if not x_values:
        raise SvgArtError("The art has no shapes")
    width, height = max(x_values) - min(x_values), max(y_values) - min(y_values)
    if width <= 0 or height <= 0:
        raise SvgArtError("The art has no area")
    return VectorArt(shapes, min(x_values), min(y_values), width, height)
