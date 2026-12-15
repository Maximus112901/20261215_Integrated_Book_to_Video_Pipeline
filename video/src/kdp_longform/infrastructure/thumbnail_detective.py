"""The detective of the thumbnail, built from the cleared rig with a new face.

Every shape comes from the rig's own files. An expression only moves or reshapes the brows, pupils
and mouth, and gives both brows one colour. The one added shape is skin, behind the head's cut-outs.
The rig passed the licence gate before it gets here.
"""

import re
import xml.etree.ElementTree as ElementTree
from collections.abc import Callable
from pathlib import Path

from PIL import Image, ImageChops, ImageFilter

from kdp_longform.application.release_settings import Expression
from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.errors import PlanError
from kdp_longform.infrastructure.figure_composer import draw_figure
from kdp_longform.infrastructure.pymupdf_rasteriser import rasterise_svg

SVG = "http://www.w3.org/2000/svg"
Box = tuple[float, float, float, float]


def path_box(data: str) -> Box:
    """The bounding box of a path of straight lines, which is all the rig's tracer writes."""
    if re.search(r"[A-Za-z]", re.sub(r"[MLZ]", "", data)):
        raise PlanError("a rig path has a curve command: only M, L and Z are read")
    numbers = [float(item) for item in re.findall(r"-?\d+(?:\.\d+)?", data)]
    xs, ys = numbers[0::2], numbers[1::2]
    return min(xs), min(ys), max(xs), max(ys)


def split_svg(source: bytes, wanted: Callable[[ElementTree.Element], bool]) -> tuple[bytes, bytes]:
    """Two copies of an SVG: the shapes that `wanted` picks, and all the others."""
    ElementTree.register_namespace("", SVG)
    copies = []
    for keep in (True, False):
        root = ElementTree.fromstring(source)
        for element in list(root):
            if wanted(element) is not keep:
                root.remove(element)
        if keep and not len(root):
            raise PlanError("the face shapes to move are not in the rig: check config/release.toml")
        copies.append(ElementTree.tostring(root))
    return copies[0], copies[1]


def _inside(box: Box) -> Callable[[ElementTree.Element], bool]:
    def wanted(element: ElementTree.Element) -> bool:
        left, top, right, bottom = path_box(element.get("d", ""))
        return left >= box[0] and top >= box[1] and right <= box[2] and bottom <= box[3]

    return wanted


def _filled(colour: str) -> Callable[[ElementTree.Element], bool]:
    return lambda element: element.get("fill", "").casefold() == colour.casefold()


def match_brows(brows: bytes, middle_x: float) -> bytes:
    """Both brows in the right brow's colour. The tracer gave the left one two other reds."""
    ElementTree.register_namespace("", SVG)
    root = ElementTree.fromstring(brows)
    right = [item for item in root if path_box(item.get("d", ""))[0] >= middle_x]
    if right:
        for element in root:
            element.set("fill", right[0].get("fill", ""))
    return ElementTree.tostring(root)


def close_gaps(layer: Image.Image) -> Image.Image:
    """Fill hairline gaps between the traced shapes of a one-colour layer. A gap in a brow shows
    the skin behind it as a pale streak, so it reads as two brows."""
    box = layer.getbbox()
    if box is None:
        return layer
    colours = layer.crop(box).getcolors(layer.width * layer.height)
    colour = max((item for item in colours if item[1][3] == 255), key=lambda item: item[0])[1]
    alpha = layer.getchannel("A")
    closed = alpha.filter(ImageFilter.MaxFilter(7)).filter(ImageFilter.MinFilter(7))
    filled = Image.new("RGBA", layer.size, colour)
    filled.putalpha(ImageChops.lighter(alpha, closed))
    return filled


def build_figure(
    rig: CharacterRig,
    expression: Expression,
    *,
    height_px: int,
    brow_box: tuple[float, ...],
    pupil_fill: str,
) -> Image.Image:
    """The rest pose with the expression, on a transparent ground, cut to the figure."""
    character = rig.character
    if character.expressions:  # a format 4 rig has its own faces: nothing is reshaped
        posed = draw_figure(rig, "stand", expression.pack_expression, height_px)
        return posed.crop(posed.getbbox())
    names = {part.name for part in character.parts}
    if expression.mouth not in names:
        raise PlanError(f"the rig has no part {expression.mouth!r}")
    scale = height_px / character.viewbox[3]
    width = round(character.viewbox[2] * scale)
    figure = Image.new("RGBA", (width, height_px))

    def draw(source: bytes) -> Image.Image:
        return rasterise_svg(source, figure.size)

    def read(part) -> bytes:
        return (Path(rig.book_folder) / part.path).read_bytes()

    # The head is also cut out round the mouth it was traced with (the rest mouth).
    rest_mouths = [part for part in character.parts if part.name.startswith("mouth") and part.rest]
    for part in sorted(character.parts, key=lambda item: item.z):
        is_mouth = part.swap is not None and part.name.startswith("mouth")
        shown = part.name == expression.mouth if is_mouth else part.rest
        if not shown:
            continue
        source = read(part)
        if part.name == "head":
            brows, rest = split_svg(source, _inside(tuple(brow_box)))
            middle_x = (brow_box[0] + brow_box[2]) / 2
            face, brow_layer = draw(rest), draw(match_brows(brows, middle_x))
            holes = [brow_layer, *(draw(read(mouth)) for mouth in rest_mouths)]
            area = tuple(round(edge * scale) for edge in brow_box)
            figure.alpha_composite(skin_under(face, holes, area))
            figure.alpha_composite(face)
            _paste_brows(figure, close_gaps(brow_layer), expression, brow_box, scale)
        elif part.name == "eyes_open":
            # Pupils only. The part's white is a ragged patch on one eye: a smudge at this size.
            pupils, _ = split_svg(source, _filled(pupil_fill))
            _paste_moved(figure, draw(pupils), expression.pupil_shift * scale, 0)
        elif is_mouth:
            _paste_reshaped(figure, draw(source), expression)
        else:
            figure.alpha_composite(draw(source))
    box = figure.getbbox()
    if box is None:
        raise PlanError("the rig drew nothing")
    return figure.crop(box)


def skin_under(
    face: Image.Image, holes: list[Image.Image], skin_area: tuple[int, ...]
) -> Image.Image:
    """The head is cut out where the brows and the mouth sit, so a moved brow or a smaller mouth
    would show the hair behind. This layer goes behind the head and shows only through those holes.
    The colour is the most common one round the brows: over the whole head, hair outnumbers skin."""
    around = face.crop(skin_area)
    colours = around.getcolors(around.width * around.height)
    skin = max((item for item in colours if item[1][3] == 255), key=lambda item: item[0])[1]
    spread = Image.new("L", face.size)
    for hole in holes:
        spread.paste(255, mask=hole.getchannel("A").point(lambda value: 255 if value else 0))
    layer = Image.new("RGBA", face.size, skin)
    layer.putalpha(spread.filter(ImageFilter.MaxFilter(7)))
    return layer


def _paste_moved(figure: Image.Image, layer: Image.Image, x: float, y: float) -> None:
    moved = Image.new("RGBA", layer.size)
    moved.paste(layer, (round(x), round(y)))
    figure.alpha_composite(moved)


def _paste_brows(figure, brows, expression: Expression, brow_box, scale: float) -> None:
    middle = round((brow_box[0] + brow_box[2]) / 2 * scale)
    for left, right, lift in (
        (0, middle, expression.left_brow_lift),
        (middle, brows.width, expression.right_brow_lift),
    ):
        half = Image.new("RGBA", brows.size)
        half.paste(brows.crop((left, 0, right, brows.height)), (left, 0))
        _paste_moved(figure, half, 0, -lift * scale)


def _paste_reshaped(figure: Image.Image, layer: Image.Image, expression: Expression) -> None:
    """The mouth, stretched around its own centre."""
    box = layer.getbbox()
    if box is None:
        return
    mouth = layer.crop(box)
    size = (
        max(1, round(mouth.width * expression.mouth_width_scale)),
        max(1, round(mouth.height * expression.mouth_height_scale)),
    )
    mouth = mouth.resize(size, Image.Resampling.LANCZOS)
    at = ((box[0] + box[2] - size[0]) // 2, (box[1] + box[3] - size[1]) // 2)
    figure.alpha_composite(mouth, at)
