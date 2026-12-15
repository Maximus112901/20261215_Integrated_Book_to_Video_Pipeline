"""The hidden figure's layers for the killer's POV cold open (ADR 0023, decisions 3 and 4).

Everything comes from the POV figure's pack rig, which passed the licence gate. Each part is
written in three looks: `colour` (the rig's own fills, for the unmasked replay), `dark` (the
masked figure: near-black, with a lit mouth and dim hands) and `rim` (one flat accent fill; a
copy behind the figure, offset, makes the rim light). The part files hold only the paths that
`figure_composer.read_paths` accepted.
"""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.character import CharacterPart
from kdp_longform.domain.character_pose import Matrix, multiply
from kdp_longform.domain.cold_open_mask import HIDDEN_GROUPS, HIDDEN_PARTS
from kdp_longform.domain.cold_open_puppet import void_pose
from kdp_longform.domain.figure import figure_parts
from kdp_longform.domain.settings import PovColdOpenSettings
from kdp_longform.infrastructure.figure_composer import moved, read_paths

COLOUR, DARK, RIM = "colour", "dark", "rim"
LOOKS = (COLOUR, DARK, RIM)
# The masked figure's fills. Near-black, so only the rim light shows its outline.
DARK_FILL = "#0B0D11"
DARK_HANDS = "#1B1F27"  # a little lighter: the hands read in the dark
LIT_MOUTH = "#E9E2D2"  # the mouth is a light shape, like a grin caught by the light


def masked_hidden(part: CharacterPart) -> bool:
    """Parts a masked frame never draws: the hair at the back, the eyes and the brows."""
    return part.name in HIDDEN_PARTS or part.swap in HIDDEN_GROUPS


def _fill(part: CharacterPart, fill: str, look: str, accent: str) -> str:
    if look == RIM:
        return accent
    if look == DARK:
        if part.swap == "mouth":
            return LIT_MOUTH
        return DARK_HANDS if part.name.startswith("hand_") else DARK_FILL
    return dict(part.recolour).get(fill, fill)


def _paths(rig: CharacterRig, part: CharacterPart) -> list[tuple[str, str]]:
    return read_paths((Path(rig.book_folder) / part.path).read_bytes(), part.path)


def _numbers(data: str) -> list[float]:
    """The coordinates of path data that has only M, L, Z, spaces and commas."""
    for letter in "MLZ,":
        data = data.replace(letter, " ")
    return [float(value) for value in data.split()]


def _svg(viewbox: tuple[float, float, float, float], body: str) -> str:
    x, y, width, height = viewbox
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{x:g} {y:g} {width:g} {height:g}" '
        f'width="{width:g}" height="{height:g}">{body}</svg>'
    )


def part_svg(rig: CharacterRig, part: CharacterPart, look: str, accent: str) -> str:
    """One part in the rig's viewbox, unmoved: the page moves it with a matrix per frame."""
    body = "".join(
        f'<path d="{data}" fill="{_fill(part, fill, look, accent)}"/>'
        for data, fill in _paths(rig, part)
    )
    return _svg(rig.character.viewbox, body)


@dataclass(frozen=True)
class PosedLayer:
    svg: str
    width: float  # rig units: the box of the drawn paths
    height: float
    left: float = 0.0  # rig units: where that box starts
    top: float = 0.0


def head_oblong(
    rig: CharacterRig,
    settings: PovColdOpenSettings,
) -> tuple[float, float, float, float]:
    """Return the generic oblong for Beat 1, in rig units for the `stand` pose.

    Returns (cx, cy, rx, ry) for an `<ellipse>` element.
    The oblong is a generic vertical ellipse, not the rig's real head. Its centre x is the posed
    head pivot x (alignment only: the pivot turns with the head, but no head width or height is
    read). Its width is a fraction of the whole torso bbox width (every torso path together: the
    first path alone is a sleeve on this rig, not the torso), its height is width x head_aspect,
    and its bottom sits (1 - head_overlap_frac) x height below the torso top. This ensures no
    hair/hat/head-size trait ever shows (ADR 0023 masking rule). The fractions in
    `config/video.toml` are tuned so this rig draws the hand-placed ellipse of the owner's
    `update_svgs.py` (150x190 at centre (512, 360) on the Retired Judge), so re-running the
    cold-open render keeps that placement instead of overwriting it.
    """
    # Posed parts in the `stand` pose. We need the head pivot x and the torso bbox.
    items = figure_parts(rig.character, "stand", None)
    head_item = next(item for item in items if item.part.name == "head")
    torso_item = next(item for item in items if item.part.name == "torso")

    # Head centre x (alignment only; never its width/height). The pivot is where the head turns,
    # centred on the head, so it stays put when only the head's drawn size changes.
    pivot_x, pivot_y = head_item.part.pivot
    scale_x, _shear_x, shear_y, _scale_y, offset_x, _offset_y = head_item.matrix
    head_cx = scale_x * pivot_x + shear_y * pivot_y + offset_x

    # Torso bbox in the `stand` pose, over every torso path together.
    torso_xs, torso_ys = [], []
    for torso_data, _colour in _paths(rig, torso_item.part):
        torso_numbers = _numbers(moved(torso_data, torso_item.matrix))
        torso_xs += torso_numbers[0::2]
        torso_ys += torso_numbers[1::2]
    torso_left = min(torso_xs)
    torso_right = max(torso_xs)
    torso_top = min(torso_ys)
    torso_width = torso_right - torso_left

    # Oblong dimensions from config fractions
    oblong_width = settings.head_width_frac * torso_width
    oblong_height = oblong_width * settings.head_aspect
    oblong_rx = oblong_width / 2
    oblong_ry = oblong_height / 2

    # Centre x = head pivot x. Bottom sits below the torso top (see docstring).
    oblong_cx = head_cx
    oblong_cy = torso_top + oblong_ry - oblong_height * settings.head_overlap_frac

    return oblong_cx, oblong_cy, oblong_rx, oblong_ry


def _head_fill(rig: CharacterRig, pose: str, look: str, accent: str) -> str:
    """The oblong's fill in one look: near-black masked, the head's own skin fill in colour.

    The hand-placed script this replaces filled the colour look with the rig's skin tone, so the
    unmasked replay shows a plain skin oval where the real head would be: no hair, hat or face.
    """
    head_item = next(
        item for item in figure_parts(rig.character, pose, None) if item.part.name == "head"
    )
    _data, head_fill = _paths(rig, head_item.part)[0]
    return _fill(head_item.part, head_fill, look, accent)


def posed_layer(
    rig: CharacterRig,
    pose: str,
    look: str,
    accent: str,
    keep: Callable[[CharacterPart], bool],
    picks: dict[str, str] | None = None,
    turns: dict[str, float] | None = None,
    add_head_oblong: bool = False,
    settings: PovColdOpenSettings | None = None,
) -> PosedLayer:
    """The parts that `keep` accepts, posed, in one SVG cropped to what they draw.

    If `add_head_oblong` is True, a generic oblong is appended (for Beat 1's shoulder
    layer), filled per look by `_head_fill`. `settings` must be provided when
    `add_head_oblong` is True.
    """
    shapes, xs, ys = [], [], []
    for item in figure_parts(rig.character, pose, None, picks=picks, extra_turns=turns):
        if not keep(item.part) or (look == DARK and masked_hidden(item.part)):
            continue
        for data, fill in _paths(rig, item.part):
            placed = moved(data, item.matrix)
            numbers = _numbers(placed)
            xs += numbers[0::2]
            ys += numbers[1::2]
            shapes.append(f'<path d="{placed}" fill="{_fill(item.part, fill, look, accent)}"/>')

    if add_head_oblong:
        if settings is None:
            raise ValueError("settings required when add_head_oblong is True")
        cx, cy, rx, ry = head_oblong(rig, settings)
        shapes.append(
            f'<ellipse cx="{cx:g}" cy="{cy:g}" rx="{rx:g}" ry="{ry:g}" '
            f'fill="{_head_fill(rig, pose, look, accent)}"/>'
        )
        # Include the ellipse extremes in the bbox so the layer crop grows to include it.
        xs += [cx - rx, cx + rx]
        ys += [cy - ry, cy + ry]

    if not shapes:
        raise ValueError(f"no part of {rig.character.name!r} is left in the {pose} layer")
    box = (min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))
    return PosedLayer(_svg(box, "".join(shapes)), box[2], box[3], box[0], box[1])


def mouth_top(rig: CharacterRig) -> float:
    """The top of the rest mouth, in rig units. The masked darkness ends just above it."""
    mouth = next(part for part in rig.character.parts if part.swap == "mouth" and part.rest)
    return min(y for data, _colour in _paths(rig, mouth) for y in _numbers(data)[1::2])


def head_shade_svg(rig: CharacterRig, line_y: float, soft: float) -> str:
    """Black over everything above `line_y` with a soft lower edge, in the head's own units, so
    it turns with the head. Wide and tall, so no hair or hat outline shows past it."""
    x, y, width, height = rig.character.viewbox
    top = y - height
    body = (
        '<defs><linearGradient id="fade" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0" stop-color="#000" stop-opacity="1"/>'
        f'<stop offset="{1 - soft / (line_y - top):.4f}" stop-color="#000" stop-opacity="1"/>'
        '<stop offset="1" stop-color="#000" stop-opacity="0"/></linearGradient></defs>'
        f'<rect x="{x - width:g}" y="{top:g}" width="{3 * width:g}" height="{line_y - top:g}" '
        'fill="url(#fade)"/>'
    )
    return _svg((x - width, top, 3 * width, line_y - top + height), body)


def _offset(matrix: Matrix, viewbox: tuple[float, float, float, float]) -> Matrix:
    """The matrix for an image whose box starts at the viewbox's corner, not at 0, 0."""
    x, y = viewbox[0], viewbox[1]
    return multiply((1, 0, 0, 1, -x, -y), multiply(matrix, (1, 0, 0, 1, x, y)))


def puppet_frames(
    rig: CharacterRig,
    settings: PovColdOpenSettings,
    first_frame: int,
    frame_count: int,
    fps: int,
) -> list[dict]:
    """One entry per frame from `first_frame`: `s` the part indices in draw order, `m` their
    matrices, `h` the head's matrix (the shade turns with it)."""
    parts = rig.character.parts
    index = {part.name: i for i, part in enumerate(parts)}
    viewbox = rig.character.viewbox
    frames = []
    for frame in range(first_frame, first_frame + frame_count):
        pose = void_pose(frame / fps, settings)
        drawn = figure_parts(
            rig.character,
            pose.pose,
            None,
            picks=pose.picks,
            lift=pose.lift,
            extra_turns=pose.turns,
        )
        matrices = {item.part.name: item.matrix for item in drawn}
        frames.append(
            {
                "s": [index[item.part.name] for item in drawn],
                "m": [_rounded(_offset(item.matrix, viewbox)) for item in drawn],
                "h": _rounded(_offset(matrices["head"], viewbox)),
            }
        )
    return frames


def hidden_indices(parts: Sequence[CharacterPart]) -> list[int]:
    return [i for i, part in enumerate(parts) if masked_hidden(part)]


def _rounded(matrix: Matrix) -> list[float]:
    return [round(value, 4) for value in matrix]
