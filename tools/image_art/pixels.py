"""Which colour or grey a pixel or traced fill becomes, and how the traced paths are written out.

Standard library only (with greys.py), so the tracers share it and the tests need no tracer.
"""

import re
from collections.abc import Iterable
from functools import cache

from greys import GREYS, is_key_green, lightness, nearest_grey

GROUND_MARK = "#FF00FF"  # stands for the keyed green ground while tracing
# A whole case scene keeps black for the darkest marks only: trace.py --grey turns a dark coat
# into a black hole (ADR 0029).
SCENE_BLACK_BELOW = 7.0
# A scene pixel is read as one of the character's own colours only when it is both clearly
# coloured and close to an anchor. Her grey anchors include white, which must not tint a wall.
ANCHOR_REACH = 60.0  # RGB distance
CHROMA_FLOOR = 40  # largest minus smallest channel
# A pale companion leaks only faint colour: with the floor above it traced as the wall grey, so it
# gets a lower floor and, to leave walls alone, a shorter reach (ADR 0032).
COMPANION_REACH = 28.0
COMPANION_CHROMA_FLOOR = 24
_COLOUR = re.compile(r"#[0-9A-F]{6}")


@cache
def to_rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[start : start + 2], 16) for start in (1, 3, 5))


def to_hex(pixel: tuple[int, int, int]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*pixel)


def _gap(pixel: tuple[int, int, int], colour: str) -> int:
    """The squared RGB distance. Whole numbers: a draft has some 170,000 colours to place."""
    red, green, blue = to_rgb(colour)
    return (pixel[0] - red) ** 2 + (pixel[1] - green) ** 2 + (pixel[2] - blue) ** 2


def _closest(pixel: tuple[int, int, int], choices: Iterable[str]) -> str:
    return min(choices, key=lambda choice: _gap(pixel, choice))


def nearest(colour: str, choices: list[str]) -> str:
    return _closest(to_rgb(colour), choices)


def anchor_table(data: dict, key: str) -> dict[str, str]:
    """`key` is grey_anchors or colour_anchors, as in a character.toml; ValueError when wrong."""
    table = data.get(key)
    if not isinstance(table, dict) or not table:
        raise ValueError(f"needs a [{key}] table")
    result = {}
    for seen, traced in table.items():
        seen, traced = str(seen).upper(), str(traced).upper()
        if not _COLOUR.fullmatch(seen) or not _COLOUR.fullmatch(traced):
            raise ValueError(f'[{key}]: write anchors as "#RRGGBB" = "#RRGGBB"')
        result[seen] = traced
    return result


def character_target(pixel: tuple[int, int, int], anchors: dict[str, str]) -> str:
    """A pixel of a character picture drawn on green: the ground, or its nearest anchor's colour."""
    if is_key_green(*pixel):
        return GROUND_MARK
    return anchors[_closest(pixel, anchors)]


def _leaked(
    pixel: tuple[int, int, int], anchors: dict[str, str], floor: int, reach: float
) -> str | None:
    """The grey of the anchor whose colour this pixel is, or None. Never black."""
    if not anchors or max(pixel) - min(pixel) < floor:
        return None
    seen = _closest(pixel, anchors)
    if _gap(pixel, seen) > reach**2 or anchors[seen] == GREYS[0]:
        return None
    return anchors[seen]


def scene_grey(
    pixel: tuple[int, int, int],
    anchors: dict[str, str],
    companion: dict[str, str] | None = None,
) -> str:
    """A pixel of a whole scene: black when near black, the companion's or the character's own grey
    where one of their colours leaked through, else the grey nearest in lightness (never black)."""
    if lightness(*pixel) < SCENE_BLACK_BELOW:
        return GREYS[0]
    own = _leaked(pixel, companion or {}, COMPANION_CHROMA_FLOOR, COMPANION_REACH)
    own = own or _leaked(pixel, anchors, CHROMA_FLOOR, ANCHOR_REACH)
    if own:
        return own
    grey = nearest_grey(*pixel)
    return GREYS[1] if grey == GREYS[0] else grey


def filled_paths(svg: str) -> list[tuple[str, str]]:
    """Each traced path element with its fill colour."""
    paths = re.findall(r"<path[^>]*/>", svg)
    return [(path, re.search(r'fill="(#[0-9A-Fa-f]{6})"', path).group(1)) for path in paths]


def snapped_paths(svg: str, choices: list[str]) -> list[str]:
    """The traced paths with each fill snapped to a choice, the ground ones left out. The tracer
    averages colours, so its fills have to be snapped again. It can also write a path with no data,
    which the build refuses."""
    paths = []
    for path, fill in filled_paths(svg):
        snapped = nearest(fill, choices)
        if snapped != GROUND_MARK and ' d=""' not in path:
            paths.append(path.replace(fill, snapped))
    return paths


def svg_document(paths: list[str], width: int | str, height: int | str) -> str:
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width} {height}" '
        'preserveAspectRatio="xMidYMid meet">\n' + "\n".join(paths) + "\n</svg>\n"
    )


def art_name(source_stem: str) -> str:
    """A ComfyUI image name without its counter."""
    return source_stem.removesuffix("_00001_")
