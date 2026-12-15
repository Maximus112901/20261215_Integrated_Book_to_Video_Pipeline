"""The pixel checks of the "full" cover template (ADR 0028).

The art of a full-front cover runs under the type, so its colours cannot be judged from the SVG
alone. Edge draws the art (and the author ground, when the design has one) without any text, and
Pillow reads the pixels. The title zone and what stands behind the words are errors; art near the
trim edge and a colour step at the spine fold are only warnings. These are design rules of this
project, not KDP rules, so the figures live here and not in config.toml. No source supports them
(ADR 0028, "Sources and gaps").
"""

import math
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from puzzlebook.config import Config
from puzzlebook.core.cover_pdf import Palette
from puzzlebook.core.layout import POINTS_PER_INCH
from puzzlebook.design.colour import ciede2000, colour_difference, contrast_ratio, to_lab
from puzzlebook.design.design_folder import CoverDesign, DesignError
from puzzlebook.design.edge import EdgeError, find_edge, screenshot
from puzzlebook.design.flat_style import MIN_TEXT_CONTRAST
from puzzlebook.puzzles.base import Rect

CHECK_PX_PER_INCH = 100
FIELD_TOLERANCE = 2.0  # CIEDE2000; closer than this counts as the same colour
MIN_TITLE_ZONE_SHARE = 0.995  # the rest is room for anti-aliased edges
MIN_BEHIND_SHARE = 0.02  # a colour covering less of the area behind a line is not judged
MAX_STRAY_SHARE = 0.005  # the edge band and the fold line may hold this much art without a warning
EDGE_BAND_IN = 0.25
FOLD_LINE_PX = 2


@dataclass(frozen=True)
class FullRegions:
    """Where the parts of a full front stand, in points from the bottom left of the cover."""

    art: Rect  # from the spine fold to the outer bleed edge, top to bottom
    trim: Rect  # the front panel
    title_zone: Rect  # to the outer bleed on the top and right; must stay the field colour
    author: Rect  # the author line's own box
    subtitle: Rect | None
    ground_height: float  # the field-colour strip under the author line; 0 for none


def _hex(pixel: tuple[int, ...]) -> str:
    return "#{:02X}{:02X}{:02X}".format(*pixel[:3])


def colour_shares(image: Image.Image) -> list[tuple[str, float]]:
    """The image's colours and the share each covers, largest first.

    Colours closer than FIELD_TOLERANCE to a larger one are counted with it, so a colour is not
    split into slivers that each fall under a threshold.
    """
    total = image.width * image.height
    counted = sorted(image.convert("RGB").getcolors(total), reverse=True)
    groups: list[list] = []  # [hex, lab, count]
    for count, pixel in counted:
        colour = _hex(pixel)
        lab = to_lab(colour)
        matches = (known for known in groups if ciede2000(lab, known[1]) <= FIELD_TOLERANCE)
        group = next(matches, None)
        if group:
            group[2] += count
        else:
            groups.append([colour, lab, count])
    shares = [(colour, count / total) for colour, _, count in groups]
    return sorted(shares, key=lambda item: item[1], reverse=True)


def off_field(image: Image.Image, field: str) -> tuple[float, str | None]:
    """The share of pixels that are not the field colour, and the commonest of their colours."""
    others = [
        (colour, share)
        for colour, share in colour_shares(image)
        if colour_difference(colour, field) > FIELD_TOLERANCE
    ]
    return sum(share for _, share in others), others[0][0] if others else None


def _crop(image: Image.Image, rect: Rect, art: Rect) -> Image.Image:
    """The part of the art picture under a rectangle given in cover points."""
    scale_x, scale_y = image.width / art.width, image.height / art.height
    left = max(0, math.floor((rect.x - art.x) * scale_x))
    right = min(image.width, math.ceil((rect.x + rect.width - art.x) * scale_x))
    top = max(0, math.floor((art.y + art.height - rect.y - rect.height) * scale_y))
    bottom = min(image.height, math.ceil((art.y + art.height - rect.y) * scale_y))
    return image.crop((left, top, max(right, left + 1), max(bottom, top + 1)))


def check_title_zone(image: Image.Image, regions: FullRegions, field: str) -> None:
    share, colour = off_field(_crop(image, regions.title_zone, regions.art), field)
    if 1 - share < MIN_TITLE_ZONE_SHARE:
        raise DesignError(
            f"Title zone: only {1 - share:.1%} of it is the field colour {field}; the full "
            f"template needs {MIN_TITLE_ZONE_SHARE:.1%}. The most common other colour there is "
            f"{colour}. Move the art down, or lower title_zone."
        )


def check_behind_text(image: Image.Image, regions: FullRegions, ink: str) -> None:
    for name, rect in (("author line", regions.author), ("subtitle", regions.subtitle)):
        if rect is None:
            continue
        for colour, share in colour_shares(_crop(image, rect, regions.art)):
            ratio = contrast_ratio(ink, colour)
            if share >= MIN_BEHIND_SHARE and ratio < MIN_TEXT_CONTRAST:
                raise DesignError(
                    f"Behind the {name}: {colour} covers {share:.1%} and has contrast "
                    f"{ratio:.2f}:1 with the text {ink}; the full template needs "
                    f"{MIN_TEXT_CONTRAST:g}:1. Set author_ground = true, or move the art."
                )


def edge_warnings(image: Image.Image, regions: FullRegions, field: str) -> list[str]:
    art, trim = regions.art, regions.trim
    band = EDGE_BAND_IN * POINTS_PER_INCH
    inner_top = trim.y + trim.height - band
    inner_right = trim.x + trim.width - band
    bands = {
        "top": Rect(art.x, inner_top, art.width, art.y + art.height - inner_top),
        "outer side": Rect(inner_right, art.y, art.x + art.width - inner_right, art.height),
        "bottom": Rect(art.x, art.y, art.width, trim.y + band - art.y),
    }
    warnings = []
    for side, rect in bands.items():
        share, _ = off_field(_crop(image, rect, art), field)
        if share > MAX_STRAY_SHARE:
            warnings.append(
                f"art within {EDGE_BAND_IN:g} in of the {side} trim edge ({share:.1%} of that "
                "band); trimming may cut it"
            )
    return warnings


def fold_warning(image: Image.Image, field: str) -> list[str]:
    share, colour = off_field(image.crop((0, 0, FOLD_LINE_PX, image.height)), field)
    if share <= MAX_STRAY_SHARE:
        return []
    return [
        f"art at the spine fold ({share:.1%} of the fold line, mostly {colour}); a colour step "
        "will show against the spine, and the fold can shift"
    ]


def judge_art(image: Image.Image, palette: Palette, regions: FullRegions) -> list[str]:
    """Raise DesignError when the art breaks a rule; otherwise return the warnings."""
    check_title_zone(image, regions, palette.background)
    check_behind_text(image, regions, palette.text)
    return [
        *edge_warnings(image, regions, palette.background),
        *fold_warning(image, palette.background),
    ]


def art_page(art_svg: str, field: str, regions: FullRegions, width: int, height: int) -> str:
    """The art alone, filling a page of the given pixel size the way the cover page places it."""
    ground = round(regions.ground_height / regions.art.height * height)
    return (
        '<!doctype html><meta charset="utf-8"><style>'
        f"html,body{{margin:0;padding:0;overflow:hidden;width:{width}px;height:{height}px;"
        f"background:{field}}}"
        f".art{{position:absolute;left:0;top:0;width:{width}px;height:{height}px}}"
        ".art svg{display:block;width:100%;height:100%}"
        f".ground{{position:absolute;left:0;bottom:0;width:{width}px;height:{ground}px;"
        f"background:{field}}}"
        f'</style><div class="art">{art_svg}</div><div class="ground"></div>'
    )


def render_art(executable: Path, design: CoverDesign, regions: FullRegions) -> Image.Image:
    scale = CHECK_PX_PER_INCH / POINTS_PER_INCH
    width = math.ceil(regions.art.width * scale)
    height = math.ceil(regions.art.height * scale)
    with tempfile.TemporaryDirectory(prefix="puzzlebook-art-", ignore_cleanup_errors=True) as work:
        page = Path(work) / "art.html"
        picture = Path(work) / "art.png"
        page.write_text(
            art_page(design.art_svg, design.palette.background, regions, width, height),
            encoding="utf-8",
        )
        screenshot(executable, page, picture, width, height)
        with Image.open(picture) as opened:
            image = opened.convert("RGB")
    if image.size != (width, height):
        raise EdgeError(f"Edge's picture is {image.size}, not {width} x {height}")
    return image


def check_full_art(design: CoverDesign, config: Config, regions: FullRegions) -> list[str]:
    """Draw the design's art and judge it; the warnings, or DesignError."""
    return judge_art(render_art(find_edge(config), design, regions), design.palette, regions)
