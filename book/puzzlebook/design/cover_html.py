"""HTML/CSS cover templates printed to PDF by Edge (ADR 0015, slice C1).

Geometry comes only from core/cover.py, text rules from core/cover_pdf.py. This module fills a
Jinja template, has Edge print it a little larger than the cover, then crops the PDF to the exact
KDP size.
"""

import hashlib
import math
import tempfile
import tomllib
from dataclasses import dataclass
from pathlib import Path
from random import Random

from jinja2 import Environment, FileSystemLoader, StrictUndefined
from pydantic import BaseModel, ConfigDict
from pypdf import PdfReader, PdfWriter
from pypdf.generic import RectangleObject
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont

from puzzlebook.config import Config
from puzzlebook.core.cover import CoverGeometry, cover_geometry
from puzzlebook.core.cover_pdf import (
    AUTHOR_PT,
    BLURB_PT,
    ORNAMENT_PT,
    PADDING_PT,
    PALETTES,
    SUBTITLE_MAX_LINES,
    SUBTITLE_PT,
    TITLE_MIN_PT,
    Palette,
    StackedTitle,
    TitleLine,
    _front_region,
    back_blurb,
    back_text_area,
    blurb_lines,
    fit_title,
    fit_title_stacked,
    spine_font_size,
    subtitle_lines,
)
from puzzlebook.core.layout import POINTS_PER_INCH
from puzzlebook.core.models import BookSpec
from puzzlebook.core.pdf import FONT_DIR, register_fonts
from puzzlebook.core.seeds import cover_texture_seed, ornament_seed
from puzzlebook.core.text_art import (
    CELL_WIDTH_RATIO,
    ROW_HEIGHT_RATIO,
    cells_across,
    divider,
    pick_ornaments,
)
from puzzlebook.design.design_folder import CoverDesign, DesignError
from puzzlebook.design.edge import EdgeError, edge_version, find_edge, print_to_pdf
from puzzlebook.design.flat_style import ray_colour
from puzzlebook.design.full_check import FullRegions, check_full_art
from puzzlebook.design.texture import GRID_FONT_PT, grain_paths, letter_grid, mix_colour
from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, Rect

TEMPLATE_DIR = Path(__file__).resolve().parent / "templates"
TEMPLATE_FILE = "cover.html.j2"
METADATA_FILE = "template.toml"
OVERSCAN_PT = 2  # Edge snaps the page size to whole device pixels; the extra is cropped away
BAND_PAD_PT = (
    20  # the band stands this far above and below the title region, as in the ReportLab cover
)
FRONT_ART_ABOVE_AUTHOR_PT = 34
SUBTITLE_GAP_PT = 16
STORY_TITLE_MAX_PT = 110  # the display titles are the cover's main picture, so they may be large
STORY_TITLE_LINE_HEIGHT = 1.02  # must match .title .line in the story template
STORY_SUBTITLE_TRACKING = 0.22  # em of letter-spacing; the story template reads it from here
SUBTITLE_LINE_HEIGHT = 1.3  # must match .subtitle .line in the story template
AUTHOR_CLEARANCE_PT = 10  # the subtitle stops this far above the author line
GRID_PAD_PT = 12  # the letter grid reaches this far past the title region
GRAIN_LIGHT_MIX = 0.08  # light specks: background mixed this far toward the text colour
GRAIN_DARK_MIX = 0.35  # dark specks: background mixed this far toward black
# The pop template: flat colours, one ink for every outline.
POP_INK = "#1B1B1E"
POP_TITLE_MAX_PT = 150
POP_TITLE_LINE_HEIGHT = 1.0  # the least the stack uses; the stacked fit may grow it
POP_TITLE_TRACKING = 0.01  # em; the base letter-spacing of a title line, set per line in the page
POP_PAD_PT = 8  # side padding of the title, ribbon text and author inside the safe area
POP_SUBTITLE_MAX_PT = 22
POP_AUTHOR_MAX_PT = 26
POP_AUTHOR_TRACKING = 0.3  # em; must match .author letter-spacing in the pop template
POP_BLURB_MAX_PT = 20
POP_RAYS = 18
POP_SKY_MIX = 0.18  # the top of the background gradient: mixed this far toward white
POP_STAGE_MIX = 0.6  # the hero card: background mixed this far toward black
POP_RIBBON_PAD_PT = 6  # the ribbon stands this far above and below its text
POP_BADGE_IN = 1.3
POP_CARD_TOP_BADGE_IN = 1.05  # smaller, so it clears the art under the card's top corner
POP_BADGE_INSET_PT = 4
POP_PILL_MAX_PT = 13  # the type size of the format and solutions stickers
POP_PILL_MAX_HEIGHT_PT = 28
POP_PILL_GAP_PT = 6
POP_PILL_PAD_PT = 9  # inside each sticker, left and right of its words
POP_PILL_TRACKING = 0.06  # em; must match .pill letter-spacing in the pop template
POP_SHADOW_IN = 0.035  # the flat title shadow
POP_EXTRUDE_STEP_IN = 0.01  # small enough that the stepped shadow prints as one solid side
POP_EXTRUDE_STEPS = 8
# type_tracking = "tight", in em
POP_TIGHT_SUBTITLE_TRACKING = 0.06
POP_TIGHT_AUTHOR_TRACKING = 0.12
POP_TIGHT_TITLE_STRETCH = 0.02  # the most a short title line is spread to fill the box
POP_STACK_TITLE_STRETCH = 0.15  # the same limit with wide tracking
# title_emphasis: the other title lines are at most this share of the emphasised line's size
POP_EMPHASIS_OTHER_RATIO = 0.7
POP_EMPHASIS_MAX_LINE_HEIGHT = 1.15
# the words before the emphasis are spaced out, so they read as a heading of their own
POP_EMPHASIS_LEAD_TRACKING = 0.14
# The full template (ADR 0028): type over a whole-front composition.
FULL_RAY_CENTRE = 0.55  # of the height under the title zone: behind the focal object
FULL_SUBTITLE_SHARE = 0.18  # of the title zone's safe height, at its foot
FULL_GAP_PT = 8  # between the title, the subtitle, the foot of the zone and the badge
FULL_BADGE_IN = 1.18  # with its 0.06 in ring
FULL_GROUND_PAD_PT = 8  # the author ground reaches this far above the author line
# The ground is drawn this far past the art on three sides: edges that coincide let a hairline
# of the art show through. Left of the art is the spine, which is the field colour anyway.
FULL_GROUND_OVERLAP_PT = 1
# Each part as (bottom, height), fractions of the front's safe area. The ribbon is the same height
# in both, so a subtitle that fits one layout fits the other.
POP_BANDS = {
    "stack": {"title": (0.68, 0.305), "ribbon_text": (0.585, 0.08), "stage": (0.12, 0.45)},
    "card-top": {"title": (0.09, 0.295), "ribbon_text": (0.91, 0.08), "stage": (0.40, 0.45)},
}
# What type_tracking = "tight" moves: a taller ribbon, so a long subtitle can be set larger.
POP_TIGHT_BANDS = {"card-top": {"ribbon_text": (0.885, 0.11), "stage": (0.395, 0.43)}}


class TemplateMetadata(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    id: str
    version: int
    origin: str  # "claude" or "owner"; "claude" makes the images disclosure YES
    licence: str


@dataclass(frozen=True)
class CoverTemplate:
    metadata: TemplateMetadata
    folder: Path
    template_hash: str  # sha256 of the template and its metadata, so a changed design is traceable


@dataclass(frozen=True)
class HtmlCoverBuild:
    path: Path
    template: CoverTemplate
    edge_version: str
    warnings: tuple[str, ...] = ()  # the full template's edge and fold warnings


def template_ids() -> list[str]:
    return sorted(
        folder.name for folder in TEMPLATE_DIR.iterdir() if (folder / METADATA_FILE).is_file()
    )


def load_template(template_id: str) -> CoverTemplate:
    # Looked up in the folder listing, never joined from the argument, so a name cannot walk out.
    if template_id not in template_ids():
        raise ValueError(
            f"Unknown HTML cover template {template_id!r}; choose from {', '.join(template_ids())}"
        )
    folder = TEMPLATE_DIR / template_id
    metadata_text = (folder / METADATA_FILE).read_bytes()
    metadata = TemplateMetadata.model_validate(tomllib.loads(metadata_text.decode("utf-8")))
    if metadata.id != template_id:
        raise ValueError(f"{METADATA_FILE} of {template_id!r} says its id is {metadata.id!r}")
    digest = hashlib.sha256((folder / TEMPLATE_FILE).read_bytes() + metadata_text).hexdigest()
    return CoverTemplate(metadata, folder, digest)


def cover_fingerprint(template: CoverTemplate, design: CoverDesign | None) -> str:
    """One hash for the template and, when there is one, the design folder.

    Redrawing the art or changing the font changes it, so the provenance key records a new design.
    """
    if design is None:
        return template.template_hash
    return hashlib.sha256((template.template_hash + design.design_hash).encode()).hexdigest()


def _inches(points: float) -> str:
    return f"{points / POINTS_PER_INCH:.5f}"


def _box(rect: Rect) -> dict[str, str]:
    """A PDF-style rectangle (origin bottom left) as CSS left/bottom/width/height in inches."""
    return {
        "left": _inches(rect.x),
        "bottom": _inches(rect.y),
        "width": _inches(rect.width),
        "height": _inches(rect.height),
    }


def _art(rows: list[str], center_x: float, top_y: float) -> dict:
    """Text art laid out like core/text_art.draw_text_art: fixed-width cells, rows from top_y."""
    cells = max(len(row) for row in rows)
    width = cells * ORNAMENT_PT * CELL_WIDTH_RATIO
    return {
        "rows": [list(row) for row in rows],
        "left": _inches(center_x - width / 2),
        "width": _inches(width),
        "bottom": _inches(top_y - len(rows) * ORNAMENT_PT * ROW_HEIGHT_RATIO),
    }


def _texture(
    book: BookSpec, geometry: CoverGeometry, title_region: Rect, design: CoverDesign | None
) -> dict | None:
    """Grain and a faded letter grid for the front panel, or None when the design has neither.

    Drawn as an SVG in points from the front's top left, so it never reaches the back or the
    barcode half. A cover with no design folder keeps its old, flat look.
    """
    if design is None or not (design.settings.grain or design.settings.grid):
        return None
    front = geometry.front
    palette = design.palette
    seed = cover_texture_seed(book.seed)
    grain = []
    if design.settings.grain:
        grain = grain_paths(
            seed,
            front.width,
            front.height,
            light=mix_colour(palette.background, palette.text, GRAIN_LIGHT_MIX),
            dark=mix_colour(palette.background, "#000000", GRAIN_DARK_MIX),
        )
    grid = []
    if design.settings.grid:
        left = max(0.0, title_region.x - front.x - GRID_PAD_PT)
        title_top = title_region.y + title_region.height
        top = max(0.0, front.y + front.height - title_top - GRID_PAD_PT)
        width = min(front.width - left, title_region.width + 2 * GRID_PAD_PT)
        height = min(front.height - top, title_region.height + 2 * GRID_PAD_PT)
        grid = letter_grid(seed + 1, left, top, width, height, palette.background, palette.text)
    return {
        "box": _box(front),
        "width": f"{front.width:.2f}",
        "height": f"{front.height:.2f}",
        "grain": grain,
        "grid": grid,
        "font_pt": GRID_FONT_PT,
    }


def _story_title_region(front_safe: Rect) -> Rect:
    return Rect(
        front_safe.x + PADDING_PT,
        front_safe.y + front_safe.height * 0.15,
        front_safe.width - 2 * PADDING_PT,
        front_safe.height * 0.27,
    )


def _tracked_width(text: str, size: float, tracking: float = STORY_SUBTITLE_TRACKING) -> float:
    # The template draws the subtitle uppercase and bold with letter-spacing, so it is measured
    # that way; measuring plain regular text let a long subtitle run past the trim edge.
    return stringWidth(text.upper(), BOLD_FONT, size) + len(text) * tracking * size


def _wrap_tracked(text: str, size: float, width: float, tracking: float) -> list[str]:
    lines: list[str] = []
    current = ""
    for word in text.split():
        candidate = f"{current} {word}".strip()
        if current and _tracked_width(candidate, size, tracking) > width:
            lines.append(current)
            current = word
        else:
            current = candidate
    return [*lines, current] if current else lines


def fit_subtitle(
    subtitle: str,
    config: Config,
    width: float,
    height: float,
    room: str,
    max_pt: float = SUBTITLE_PT,
    tracking: float = STORY_SUBTITLE_TRACKING,
) -> tuple[list[str], float]:
    """Wrapped lines and the largest size (down to KDP's font minimum) that fit a box.

    Raises ValueError, naming `room`, when even the smallest allowed size does not fit, so export
    can refuse before it writes a file. Both illustrated templates set the subtitle the same way.
    """
    register_fonts(config)
    size = max_pt
    while size >= config.kdp.fonts.min_pt:
        lines = _wrap_tracked(subtitle, size, width, tracking)
        fits = (
            len(lines) <= SUBTITLE_MAX_LINES
            and len(lines) * size * SUBTITLE_LINE_HEIGHT <= height
            and all(_tracked_width(line, size, tracking) <= width for line in lines)
        )
        if fits:
            return lines, size
        size -= 1
    raise ValueError(
        f"The subtitle does not fit {room} on this cover, even at the smallest allowed size "
        f"({config.kdp.fonts.min_pt:g} pt). Shorten the keyword or the related terms."
    )


def story_subtitle(
    subtitle: str, config: Config, geometry: CoverGeometry
) -> tuple[list[str], float]:
    """The subtitle for the story front: the room is the gap between the title and the author."""
    front_safe, _ = _front_region(geometry, config)
    title_region = _story_title_region(front_safe)
    top = title_region.y - SUBTITLE_GAP_PT
    height = top - (front_safe.y + PADDING_PT + AUTHOR_PT + AUTHOR_CLEARANCE_PT)
    return fit_subtitle(
        subtitle, config, title_region.width, height, "between the title and the author"
    )


def _pop_regions(front_safe: Rect, layout: str = "stack", tight: bool = False) -> dict[str, Rect]:
    """Where the pop front's parts stand in one layout."""
    regions = {}
    bands = POP_BANDS[layout] | (POP_TIGHT_BANDS.get(layout, {}) if tight else {})
    for part, (bottom, height) in bands.items():
        pad = 0 if part == "stage" else POP_PAD_PT  # only the words are held in from the sides
        regions[part] = Rect(
            front_safe.x + pad,
            front_safe.y + front_safe.height * bottom,
            front_safe.width - 2 * pad,
            front_safe.height * height,
        )
    return regions


def _upright_fit_box(region: Rect, tilt_deg: float, depth_pt: float) -> Rect:
    """The largest upright box of the region's shape that stays inside it once tilted.

    The page rotates the box about its centre. The extrusion hangs off two sides only; it is
    counted on all four, which is a little tight but holds for either tilt direction.
    """
    cos = math.cos(math.radians(abs(tilt_deg)))
    sin = math.sin(math.radians(abs(tilt_deg)))
    slack = 2 * depth_pt * (cos + sin)
    scale = min(
        (region.width - slack) / (region.width * cos + region.height * sin),
        (region.height - slack) / (region.width * sin + region.height * cos),
    )
    width, height = region.width * scale, region.height * scale
    return Rect(
        region.x + (region.width - width) / 2,
        region.y + (region.height - height) / 2,
        width,
        height,
    )


def _title_shadow(ink: str, extrude: bool) -> str:
    """The title's CSS text-shadow: one flat offset, or solid steps with no blur (stays vector)."""
    if not extrude:
        return f"{POP_SHADOW_IN}in {POP_SHADOW_IN}in 0 {ink}"
    offsets = (f"{step * POP_EXTRUDE_STEP_IN:.3f}in" for step in range(1, POP_EXTRUDE_STEPS + 1))
    return ", ".join(f"{offset} {offset} 0 {ink}" for offset in offsets)


def pop_subtitle(
    subtitle: str,
    config: Config,
    geometry: CoverGeometry,
    arrangement: str = "stack",
    tight: bool = False,
) -> tuple[list[str], float]:
    """The subtitle for the pop front: the room is the ribbon under the title.

    The defaults are the widest spacing and the shortest ribbon a design can pick, so a check
    without a design is the stricter one.
    """
    front_safe, _ = _front_region(geometry, config)
    ribbon = _pop_regions(front_safe, arrangement, tight)["ribbon_text"]
    return fit_subtitle(
        subtitle,
        config,
        ribbon.width,
        ribbon.height,
        "on its ribbon",
        POP_SUBTITLE_MAX_PT,
        POP_TIGHT_SUBTITLE_TRACKING if tight else STORY_SUBTITLE_TRACKING,
    )


def _emphasis_title(
    text: str, phrase: str, width: float, height: float, font: str
) -> tuple[StackedTitle, int]:
    """The title with `phrase` alone on the largest line, and that line's index.

    The words before and after it share one smaller size, shrunk only if a line is too wide.
    """
    words, wanted = text.split(), phrase.upper().split()
    starts = [i for i in range(len(words)) if words[i : i + len(wanted)] == wanted]
    if not wanted or not starts:
        raise ValueError(
            f"title_emphasis {phrase!r} is not a run of whole words in the title {text!r}"
        )
    start, end = starts[0], starts[0] + len(wanted)
    before, after = " ".join(words[:start]), " ".join(words[end:])
    parts = [part for part in (before, " ".join(wanted), after) if part]
    emphasis = 1 if before else 0
    # CSS letter-spacing follows every character, the last one included.
    tracking = [POP_TITLE_TRACKING] * len(parts)
    if before:
        tracking[0] = POP_EMPHASIS_LEAD_TRACKING
    units = [
        stringWidth(part, font, 1) + len(part) * spacing
        for part, spacing in zip(parts, tracking, strict=True)
    ]
    sizes = [min(POP_TITLE_MAX_PT, width / unit) for unit in units]
    others = [size for i, size in enumerate(sizes) if i != emphasis]
    if others:
        shared = min(*others, sizes[emphasis] * POP_EMPHASIS_OTHER_RATIO)
        sizes = [size if i == emphasis else shared for i, size in enumerate(sizes)]
    shrink = min(1.0, height / (sum(sizes) * POP_TITLE_LINE_HEIGHT))
    sizes = [math.floor(size * shrink * 100) / 100 for size in sizes]
    if min(sizes) < TITLE_MIN_PT:
        raise ValueError(f"The title does not fit this cover with title_emphasis {phrase!r}")
    line_height = min(POP_EMPHASIS_MAX_LINE_HEIGHT, max(POP_TITLE_LINE_HEIGHT, height / sum(sizes)))
    lines = tuple(
        TitleLine(part, size, spacing)
        for part, size, spacing in zip(parts, sizes, tracking, strict=True)
    )
    return StackedTitle(lines, line_height), emphasis


def _sunburst(width: float, height: float, centre_x: float, centre_y: float, colour: str) -> dict:
    """Flat wedges fanning out from a point, in SVG points from the top left of a box.

    Plain polygons in one solid colour, so Chromium keeps them as vectors (see texture.py). They
    run far past the box and the SVG's own edge clips them.
    """
    reach = 1.5 * math.hypot(width, height)
    step = 2 * math.pi / POP_RAYS
    paths = []
    for i in range(POP_RAYS):
        start, end = i * step, i * step + step / 2
        paths.append(
            f"M{centre_x:.2f} {centre_y:.2f}"
            f"L{centre_x + reach * math.cos(start):.2f} {centre_y + reach * math.sin(start):.2f}"
            f"L{centre_x + reach * math.cos(end):.2f} {centre_y + reach * math.sin(end):.2f}Z"
        )
    return {"colour": colour, "paths": paths}


def _title_font(design: CoverDesign | None) -> str:
    """The reportlab name of the font the page prints the title in, registered on first use."""
    if design is None:
        return BOLD_FONT
    font = f"Title-{design.font.id}"
    if font not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(TTFont(font, str(FONT_DIR / design.font.file)))
    return font


def _title_stack(
    book: BookSpec, design: CoverDesign | None, region: Rect, tight: bool
) -> tuple[StackedTitle, int | None]:
    """The title set in its box as the design asks, and the emphasised line's index, if any."""
    font = _title_font(design)
    text = book.title.upper()
    emphasis = design.settings.title_emphasis if design else None
    if emphasis:
        return _emphasis_title(text, emphasis, region.width, region.height, font)
    if design is None or design.settings.stacked_title:
        title = fit_title_stacked(
            text,
            region.width,
            region.height,
            font=font,
            max_pt=POP_TITLE_MAX_PT,
            line_height=POP_TITLE_LINE_HEIGHT,
            base_tracking_em=POP_TITLE_TRACKING,
            max_extra_tracking_em=POP_TIGHT_TITLE_STRETCH if tight else POP_STACK_TITLE_STRETCH,
        )
        return title, None
    lines, size = fit_title(
        text,
        region.width,
        region.height,
        font=font,
        max_pt=POP_TITLE_MAX_PT,
        line_height=POP_TITLE_LINE_HEIGHT,
    )
    title = StackedTitle(
        tuple(TitleLine(line, size, POP_TITLE_TRACKING) for line in lines), POP_TITLE_LINE_HEIGHT
    )
    return title, None


def _accent_line(
    design: CoverDesign | None, title: StackedTitle, emphasis_line: int | None
) -> int | None:
    """The title line that takes the accent colour, if the design asks for one."""
    if not (design and design.settings.title_accent):
        return None
    if emphasis_line is not None:
        return emphasis_line
    return max(range(len(title.lines)), key=lambda i: title.lines[i].pt)


def _line_context(title: StackedTitle) -> list[dict]:
    return [
        {"text": line.text, "pt": line.pt, "tracking_em": line.tracking_em} for line in title.lines
    ]


def _fit_author(author: str, width: float, tracking: float) -> tuple[float, float]:
    """The author's size, as large as the width allows, and the width the line then takes."""
    natural = stringWidth(author.upper(), BOLD_FONT, 1) + len(author) * tracking
    size = min(POP_AUTHOR_MAX_PT, width / max(natural, 1))
    return size, natural * size


def _fit_blurb(
    blurb: str, geometry: CoverGeometry, back_area: Rect
) -> tuple[list[str], float, dict[str, str]]:
    """The back text as large as the area above the barcode half allows, and its CSS place."""
    size = POP_BLURB_MAX_PT
    while True:
        lines = blurb_lines(blurb, BODY_FONT, size, back_area.width - 2 * PADDING_PT)
        fits = len(lines) * size * 1.2 <= back_area.height - PADDING_PT
        if fits or size <= BLURB_PT:
            break
        size -= 1
    box = {
        "left": _inches(back_area.x),
        "width": _inches(back_area.width),
        "top": _inches(geometry.height - (back_area.y + back_area.height - PADDING_PT)),
    }
    return lines, size, box


def _full_regions(
    front_safe: Rect, geometry: CoverGeometry, zone: float, subtitle: bool
) -> tuple[Rect, Rect, Rect | None]:
    """The title zone, and inside it the title's box and the subtitle's box."""
    front = geometry.front
    zone_bottom = front.y + front.height * (1 - zone)
    title_zone = Rect(front.x, zone_bottom, geometry.width - front.x, geometry.height - zone_bottom)
    left, width = front_safe.x + POP_PAD_PT, front_safe.width - 2 * POP_PAD_PT
    top = front_safe.y + front_safe.height
    title_bottom = zone_bottom + FULL_GAP_PT
    subtitle_region = None
    if subtitle:
        height = (top - zone_bottom) * FULL_SUBTITLE_SHARE
        subtitle_region = Rect(left, title_bottom, width, height)
        title_bottom += height + FULL_GAP_PT
    return title_zone, Rect(left, title_bottom, width, top - title_bottom), subtitle_region


def _ground_box(art: Rect, height: float) -> Rect:
    overlap = FULL_GROUND_OVERLAP_PT
    return Rect(art.x - overlap, -overlap, art.width + 2 * overlap, height + overlap)


def _full_layout(
    book: BookSpec,
    config: Config,
    geometry: CoverGeometry,
    subtitle: str | None,
    design: CoverDesign,
    blurb: str,
    back_area: Rect,
) -> dict:
    """Layout for the full template: the art over the whole front, the title in a zone it leaves
    clear, a badge and the author line over it, and the pop back.

    "regions" holds the same places as rectangles, for the pixel check.
    """
    settings = design.settings
    front_safe, _ = _front_region(geometry, config)
    tight = settings.type_tracking == "tight"
    title_zone, title_region, subtitle_region = _full_regions(
        front_safe, geometry, settings.title_zone, bool(subtitle)
    )
    title, emphasis_line = _title_stack(book, design, title_region, tight)
    # No ribbon to fill here, so the subtitle is always set tight; wide spacing wrapped it early.
    subtitle_tracking = POP_TIGHT_SUBTITLE_TRACKING
    subtitle_text: list[str] = []
    subtitle_pt, subtitle_ink = SUBTITLE_PT, None
    if subtitle:
        subtitle_text, subtitle_pt = fit_subtitle(
            subtitle,
            config,
            subtitle_region.width,
            subtitle_region.height,
            "under the title",
            POP_SUBTITLE_MAX_PT,
            subtitle_tracking,
        )
        # The lines are centred in their box, so only the middle of it has words in front.
        ink_width = max(
            _tracked_width(line, subtitle_pt, subtitle_tracking) for line in subtitle_text
        )
        ink_height = len(subtitle_text) * subtitle_pt * SUBTITLE_LINE_HEIGHT
        subtitle_ink = Rect(
            subtitle_region.x + (subtitle_region.width - ink_width) / 2,
            subtitle_region.y + (subtitle_region.height - ink_height) / 2,
            ink_width,
            ink_height,
        )
    author_tracking = POP_TIGHT_AUTHOR_TRACKING if tight else POP_AUTHOR_TRACKING
    author_width = front_safe.width - 2 * POP_PAD_PT
    author_pt, author_ink = _fit_author(book.author, author_width, author_tracking)
    author = Rect(front_safe.x + POP_PAD_PT, front_safe.y + PADDING_PT, author_width, author_pt)
    ground_height = author.y + author_pt + FULL_GROUND_PAD_PT if settings.author_ground else 0.0
    art = _front_wrap(geometry)
    badge = None
    if settings.badge != "none":
        size = FULL_BADGE_IN * POINTS_PER_INCH
        left = front_safe.x + POP_BADGE_INSET_PT
        if settings.badge == "right":
            left = front_safe.x + front_safe.width - size - POP_BADGE_INSET_PT
        badge = _badge(Rect(left, title_zone.y - FULL_GAP_PT - size, size, size))
    wrapped_blurb, blurb_pt, blurb_box = _fit_blurb(blurb, geometry, back_area)
    burst = None
    if settings.rays:
        # Behind the art, whose own field is see-through, over the whole front and its bleed.
        centre_y = art.height - title_zone.y * FULL_RAY_CENTRE
        burst = {
            "width": f"{art.width:.2f}",
            "height": f"{art.height:.2f}",
            **_sunburst(
                art.width,
                art.height,
                geometry.front.x + geometry.front.width / 2 - art.x,
                centre_y,
                ray_colour(design.palette.background),
            ),
        }
    return {
        "burst": burst,
        "regions": FullRegions(
            art=art,
            trim=geometry.front,
            title_zone=title_zone,
            author=Rect(
                author.x + (author.width - author_ink) / 2, author.y, author_ink, author_pt
            ),
            subtitle=subtitle_ink,
            ground_height=ground_height,
        ),
        "art_box": _box(art),
        "ground_box": _box(_ground_box(art, ground_height)) if ground_height else None,
        "title_box": _box(title_region),
        "title_lines": _line_context(title),
        "title_line_height": title.line_height,
        "accent_line_index": _accent_line(design, title, emphasis_line),
        "subtitle_lines": subtitle_text,
        "subtitle_pt": subtitle_pt,
        "subtitle_tracking": subtitle_tracking,
        "subtitle_box": _box(subtitle_region) if subtitle_region else None,
        "badge": badge,
        "puzzle_count": len(book.puzzles),  # from the built book, never typed in
        "author_box": _box(author),
        "author_pt": author_pt,
        "author_tracking": author_tracking,
        "blurb_lines": wrapped_blurb,
        "blurb_pt": blurb_pt,
        "blurb_box": blurb_box,
    }


def _badge(box: Rect) -> dict:
    """The round puzzle-count badge: its box and its two type sizes."""
    return {"box": _box(box), "count_pt": box.width * 0.40, "what_pt": box.width * 0.13}


def _pill_texts(book: BookSpec, kinds: list[str], config: Config) -> list[str]:
    """The words of the extra stickers, taken from the built book and never typed in."""
    from puzzlebook.puzzles import REGISTRY  # importing the package registers every plugin

    # Only a large print book has a type floor, so the sticker cannot claim what is not built.
    if "large-print" in kinds and config.layout.type_floor is None:
        raise ValueError('The "large-print" badge needs a large print book')
    words = {
        "large-print": "Large Print",
        "format": REGISTRY[book.type_id].name if book.type_id in REGISTRY else None,
        "solutions": "Solutions Included",
    }
    return [words[kind].upper() for kind in kinds if words.get(kind)]


def _pop_pills(
    texts: list[str], region: Rect, config: Config, arrangement: str
) -> tuple[list[dict], float]:
    """Row of stickers in a region, right aligned. The type is as large as the region's width and
    height allow, and a row that cannot reach the minimum type size is refused."""
    if not texts:
        return [], 0.0
    height = min(region.height, POP_PILL_MAX_HEIGHT_PT)
    size = min(POP_PILL_MAX_PT, height * 0.5)
    while True:
        widths = [
            stringWidth(text, BOLD_FONT, size) * (1 + POP_PILL_TRACKING) + 2 * POP_PILL_PAD_PT
            for text in texts
        ]
        total = sum(widths) + POP_PILL_GAP_PT * (len(texts) - 1)
        if total <= region.width:
            break
        size -= 0.5
        if size < config.kdp.fonts.min_pt:
            raise ValueError(
                f"the badges {texts} do not fit beside the card in the {arrangement} layout"
            )
    pills = []
    x = region.x + region.width - total
    y = region.y + (region.height - height) / 2
    for text, width in zip(texts, widths, strict=True):
        pills.append({"box": _box(Rect(x, y, width, height)), "text": text})
        x += width + POP_PILL_GAP_PT
    return pills, size


def _front_wrap(geometry: CoverGeometry) -> Rect:
    """The front with its bleed: from the spine fold to the outer edge, top to bottom."""
    return Rect(geometry.front.x, 0, geometry.width - geometry.front.x, geometry.height)


def _pop_layout(
    book: BookSpec,
    config: Config,
    geometry: CoverGeometry,
    palette: Palette,
    subtitle: str | None,
    design: CoverDesign | None,
    blurb: str,
    back_area: Rect,
) -> dict:
    """Layout for the flat pop template: title, ribbon, hero card, badge, author, back text.

    The design's layout says which of title and card stands on top. Fractions are of the front's
    safe area, so KDP's margin holds for every word. Colours are solid mixes of the palette;
    nothing uses alpha, a filter or a blur. The text is set as large as its box allows, so the
    cover reads at thumbnail size.
    """
    front_safe, _ = _front_region(geometry, config)
    flat = design is not None and design.settings.style == "flat"
    arrangement = design.settings.layout if design else "stack"
    tilt = design.settings.title_tilt if design else 0.0
    extrude = design.settings.title_extrude if design else False
    tight = design is not None and design.settings.type_tracking == "tight"
    regions = _pop_regions(front_safe, arrangement, tight)
    depth_pt = POP_EXTRUDE_STEPS * POP_EXTRUDE_STEP_IN * POINTS_PER_INCH if extrude else 0.0
    title_region = _upright_fit_box(regions["title"], tilt, depth_pt)
    subtitle_tracking = POP_TIGHT_SUBTITLE_TRACKING if tight else STORY_SUBTITLE_TRACKING
    author_tracking = POP_TIGHT_AUTHOR_TRACKING if tight else POP_AUTHOR_TRACKING
    title, emphasis_line = _title_stack(book, design, title_region, tight)
    ribbon_lines, ribbon_pt = (
        pop_subtitle(subtitle, config, geometry, arrangement, tight)
        if subtitle
        else ([], SUBTITLE_PT)
    )
    # The author is as large as the front is wide, whatever the name's length.
    author_width = front_safe.width - 2 * POP_PAD_PT
    author_pt, _ = _fit_author(book.author, author_width, author_tracking)
    wrapped_blurb, blurb_pt, blurb_box = _fit_blurb(blurb, geometry, back_area)
    stage = regions["stage"]
    ribbon_text = regions["ribbon_text"]
    # The ribbon runs from the spine fold to past the right edge, like a band on the old covers.
    ribbon = Rect(
        geometry.front.x,
        ribbon_text.y - POP_RIBBON_PAD_PT,
        geometry.width - geometry.front.x + OVERSCAN_PT * 2,
        ribbon_text.height + 2 * POP_RIBBON_PAD_PT,
    )
    badge_in = POP_CARD_TOP_BADGE_IN if arrangement == "card-top" else POP_BADGE_IN
    badge_pt = badge_in * POINTS_PER_INCH
    # Sticker style: it overlaps a corner of the card, away from the title and the author line:
    # bottom right, or top left (just under the ribbon) when the title stands below the card.
    if arrangement == "card-top":
        badge_x = stage.x + POP_BADGE_INSET_PT
        badge_y = stage.y + stage.height - badge_pt * 0.65
    else:
        badge_x = stage.x + stage.width - badge_pt - POP_BADGE_INSET_PT
        badge_y = stage.y - badge_pt * 0.3
    badge = Rect(badge_x, badge_y, badge_pt, badge_pt)
    # Extra stickers (B3). card-top: in the gap between the card and the ribbon. stack: over the
    # card's lower edge, which the author line below leaves free.
    pill_texts = _pill_texts(book, list(design.settings.badges), config) if design else []
    if arrangement == "card-top":
        card_top = stage.y + stage.height
        pill_region = Rect(
            stage.x, card_top, stage.width, ribbon_text.y - POP_RIBBON_PAD_PT - card_top
        )
    else:
        pill_region = Rect(
            stage.x, stage.y - POP_PILL_MAX_HEIGHT_PT / 2, stage.width, POP_PILL_MAX_HEIGHT_PT
        )
    pills, pill_pt = _pop_pills(pill_texts, pill_region, config, arrangement)
    # The rays fan out from the card's centre over the whole right half of the wrap, bleed included.
    burst_box = _front_wrap(geometry)
    burst = _sunburst(
        burst_box.width,
        burst_box.height,
        stage.x + stage.width / 2 - burst_box.x,
        burst_box.height - (stage.y + stage.height / 2),
        ray_colour(palette.background),
    )
    return {
        "flat": flat,  # the page then drops every outline, shadow, the gradient and the art card
        "ink": POP_INK,
        "sky": mix_colour(palette.background, "#FFFFFF", POP_SKY_MIX),
        "stage_fill": mix_colour(palette.background, "#000000", POP_STAGE_MIX),
        "rays": design.settings.rays if design else True,
        "burst_box": _box(burst_box),
        "burst_width": f"{burst_box.width:.2f}",
        "burst_height": f"{burst_box.height:.2f}",
        "burst": burst,
        "title_box": _box(title_region),
        "title_lines": _line_context(title),
        "title_line_height": title.line_height,
        "title_rotate_deg": tilt,
        "title_shadow": _title_shadow(POP_INK, extrude),
        "accent_line_index": _accent_line(design, title, emphasis_line),
        "ribbon_box": _box(ribbon),
        "ribbon_text_box": _box(ribbon_text),
        "subtitle_lines": ribbon_lines,
        "subtitle_pt": ribbon_pt,
        "subtitle_tracking": subtitle_tracking,
        "stage_box": _box(stage),
        **{f"badge_{key}": value for key, value in _badge(badge).items()},
        "puzzle_count": len(book.puzzles),  # from the built book, never typed in
        "pills": pills,
        "pill_pt": pill_pt,
        "author_box": _box(
            Rect(front_safe.x + POP_PAD_PT, front_safe.y + PADDING_PT, author_width, author_pt)
        ),
        "author_pt": author_pt,
        "author_tracking": author_tracking,
        "blurb_lines": wrapped_blurb,
        "blurb_pt": blurb_pt,
        "blurb_box": blurb_box,
    }


def _story_layout(
    book: BookSpec,
    config: Config,
    geometry: CoverGeometry,
    subtitle: str | None,
    design: CoverDesign | None,
) -> dict:
    """Front layout for the illustrated templates: art on top, title below, author at the foot.

    Fractions are of the front's safe area, so the same rules as the band cover keep every
    word inside KDP's margin. The title is refitted here because the band's region is taller.
    """
    front_safe, _ = _front_region(geometry, config)
    height = front_safe.height
    title_region = _story_title_region(front_safe)
    # Measured with the font the page will print, and in capitals because the template
    # upper-cases the title; otherwise a narrow display font is sized for the wrong widths.
    lines, size = fit_title(
        book.title.upper(),
        title_region.width,
        title_region.height,
        font=_title_font(design),
        max_pt=STORY_TITLE_MAX_PT,
        line_height=STORY_TITLE_LINE_HEIGHT,
    )
    subtitle_text, subtitle_pt = (
        story_subtitle(subtitle, config, geometry) if subtitle else ([], SUBTITLE_PT)
    )
    return {
        "texture": _texture(book, geometry, title_region, design),
        "art_box": _box(
            Rect(front_safe.x, front_safe.y + height * 0.44, front_safe.width, height * 0.56)
        ),
        "title_box": _box(title_region),
        "title_lines": lines,
        "title_pt": size,
        "title_line_height": STORY_TITLE_LINE_HEIGHT,
        "subtitle_lines": subtitle_text,
        "subtitle_pt": subtitle_pt,
        "subtitle_tracking": STORY_SUBTITLE_TRACKING,
        "subtitle_box": {
            "left": _inches(title_region.x),
            "width": _inches(title_region.width),
            "top": _inches(geometry.height - (title_region.y - SUBTITLE_GAP_PT)),
        },
        "puzzle_count": len(book.puzzles),  # from the built book, never typed in
        "front_safe_box": _box(front_safe),
    }


def _context(
    book: BookSpec,
    config: Config,
    geometry: CoverGeometry,
    palette: Palette,
    subtitle: str | None,
    design: CoverDesign | None = None,
    template_id: str = "",
) -> dict:
    inset = config.kdp.cover.text_inside_trim_in * POINTS_PER_INCH
    front_safe, region = _front_region(geometry, config)
    center_x = front_safe.x + front_safe.width / 2
    title_lines, title_pt = fit_title(book.title, region.width, region.height)
    band_bottom = region.y - BAND_PAD_PT
    band = Rect(
        geometry.front.x,
        band_bottom,
        geometry.width - geometry.front.x + OVERSCAN_PT * 2,  # past the cover edge: bleed colour
        region.height + 2 * BAND_PAD_PT,
    )
    ornaments = pick_ornaments(Random(ornament_seed(book.seed)))  # matches the interior's
    front_rows = divider(ornaments, cells_across(region.width * 0.6, ORNAMENT_PT))
    author_bottom = front_safe.y + PADDING_PT
    blurb = back_blurb(
        len(book.puzzles),
        book.params.get("size"),
        book.page_count,
        len(book.story.mysteries) if book.story else 0,
    )

    barcode_margin = config.kdp.cover.barcode_margin_in * POINTS_PER_INCH
    back_area = back_text_area(geometry.back, inset, barcode_margin)
    wrapped_blurb = blurb_lines(blurb, BODY_FONT, BLURB_PT, back_area.width - 2 * PADDING_PT)
    blurb_top = back_area.y + back_area.height - PADDING_PT
    blurb_bottom = blurb_top - len(wrapped_blurb) * BLURB_PT * 1.2
    divider_top = blurb_bottom - 12
    back_art = None
    if divider_top - ORNAMENT_PT * 2 > back_area.y:  # never into the barcode half
        rows = divider(ornaments, cells_across(back_area.width * 0.5, ORNAMENT_PT))
        back_art = _art(rows, back_area.x + back_area.width / 2, divider_top)

    spine = None
    if geometry.has_spine_text:
        text = f"{book.title} - {book.author}"
        clearance = config.kdp.cover.spine_text_clearance_in * POINTS_PER_INCH
        size = spine_font_size(
            geometry.spine.width,
            geometry.spine.height - 2 * inset,
            clearance,
            stringWidth(text, BOLD_FONT, 1),
            config.kdp.fonts.min_pt,
        )
        if size is not None:
            spine = {"box": _box(geometry.spine), "size_pt": f"{size:.2f}", "text": text}

    subtitle_box = None
    wrapped_subtitle: list[str] = []
    if subtitle:
        wrapped_subtitle = subtitle_lines(subtitle, config, book.page_count)
        subtitle_box = {
            "left": _inches(region.x),
            "width": _inches(region.width),
            "top": _inches(geometry.height - (band_bottom - SUBTITLE_GAP_PT)),
        }

    bold_font_url = (FONT_DIR / f"{config.layout.font_bold}.ttf").as_uri()
    return {
        "title": book.title,
        "author": book.author,
        "palette": palette,
        "regular_font_url": (FONT_DIR / f"{config.layout.font_regular}.ttf").as_uri(),
        "bold_font_url": bold_font_url,
        "page_width_pt": math.ceil(geometry.width) + OVERSCAN_PT,
        "page_height_pt": math.ceil(geometry.height) + OVERSCAN_PT,
        "width_in": _inches(geometry.width),
        "height_in": _inches(geometry.height),
        "band": _box(band),
        "title_box": _box(region),
        "title_lines": title_lines,
        "title_pt": title_pt,
        "subtitle_lines": wrapped_subtitle,
        "subtitle_box": subtitle_box,
        "subtitle_pt": SUBTITLE_PT,
        "author_box": _box(Rect(front_safe.x, author_bottom, front_safe.width, AUTHOR_PT)),
        "author_pt": AUTHOR_PT,
        "front_art": _art(
            front_rows, center_x, author_bottom + AUTHOR_PT + FRONT_ART_ABOVE_AUTHOR_PT
        ),
        "blurb_lines": wrapped_blurb,
        "blurb_box": {
            "left": _inches(back_area.x),
            "width": _inches(back_area.width),
            "top": _inches(geometry.height - blurb_top),
        },
        "blurb_pt": BLURB_PT,
        "back_art": back_art,
        "spine": spine,
        "ornament_pt": ORNAMENT_PT,
        "art_row_ratio": ROW_HEIGHT_RATIO,
        "art_cell_ratio": CELL_WIDTH_RATIO,
        "front_box": _box(geometry.front),
        # Only the template in use: a subtitle that does not fit one must not break another cover.
        "story": _story_layout(book, config, geometry, subtitle, design)
        if template_id == "story"
        else None,
        "pop": _pop_layout(book, config, geometry, palette, subtitle, design, blurb, back_area)
        if template_id == "pop"
        else None,
        "full": _full_layout(book, config, geometry, subtitle, design, blurb, back_area)
        if template_id == "full"
        else None,
        "art_svg": design.art_svg if design else None,
        "glow": design.settings.glow if design else True,
        "dots": design.settings.dots if design else True,
        # Font synthesis is off in the template, so the weight must be the real file's weight.
        "title_font_url": (FONT_DIR / design.font.file).as_uri() if design else bold_font_url,
        "title_font_weight": design.font.weight if design else 700,
    }


def crop_to_cover(
    printed: Path, geometry: CoverGeometry, out_path: Path, title: str, author: str
) -> None:
    """Cut Edge's page down to the exact KDP size. The cover sits at the page's top left."""
    reader = PdfReader(printed)
    if len(reader.pages) != 1:
        raise EdgeError(f"Edge printed {len(reader.pages)} pages; a cover must be one page")
    page = reader.pages[0]
    left, bottom = float(page.mediabox.left), float(page.mediabox.bottom)
    right, top = float(page.mediabox.right), float(page.mediabox.top)
    if right - left < geometry.width or top - bottom < geometry.height:
        raise EdgeError(
            f"Edge's page ({right - left:.2f} x {top - bottom:.2f} pt) is smaller than the cover "
            f"({geometry.width:.2f} x {geometry.height:.2f} pt)"
        )
    exact = RectangleObject([left, top - geometry.height, left + geometry.width, top])
    page.mediabox = exact
    page.cropbox = exact
    page.trimbox = exact
    writer = PdfWriter()
    writer.add_page(page)
    writer.add_metadata({"/Title": title, "/Author": author})
    out_path.parent.mkdir(parents=True, exist_ok=True)
    with out_path.open("wb") as handle:
        writer.write(handle)


def require_full_design(template_id: str, design: CoverDesign | None) -> None:
    """The full template is its art, so it only builds from a design written for it."""
    if template_id == "full" and (design is None or design.settings.template != "full"):
        raise DesignError('The full template needs a design folder with template = "full"')


def check_full_cover(
    book: BookSpec, config: Config, subtitle: str | None, design: CoverDesign | None
) -> list[str]:
    """The full template's art check for this book: the warnings, or DesignError (ADR 0028)."""
    require_full_design("full", design)
    register_fonts(config)
    geometry = cover_geometry(config, book.page_count)
    context = _context(book, config, geometry, design.palette, subtitle, design, "full")
    return check_full_art(design, config, context["full"]["regions"])


def cover_html_page(
    book: BookSpec,
    config: Config,
    template: CoverTemplate,
    palette: Palette,
    subtitle: str | None,
    design: CoverDesign | None,
) -> str:
    """The page Edge prints, as a string."""
    require_full_design(template.metadata.id, design)
    register_fonts(config)  # the text rules measure with the same font files the page loads
    geometry = cover_geometry(config, book.page_count)
    context = _context(book, config, geometry, palette, subtitle, design, template.metadata.id)
    environment = Environment(
        loader=FileSystemLoader(template.folder),
        autoescape=True,
        undefined=StrictUndefined,
        keep_trailing_newline=True,
    )
    return environment.get_template(TEMPLATE_FILE).render(context)


def render_html_cover(
    book: BookSpec,
    config: Config,
    template_id: str,
    palette_name: str,
    subtitle: str | None,
    out_path: Path,
    design: CoverDesign | None = None,
    check_art: bool = True,
) -> HtmlCoverBuild:
    """A full cover's art is checked here before the cover file is written, and the build carries
    the warnings. Pass check_art=False only after running check_full_cover on the same inputs."""
    template = load_template(template_id)
    require_full_design(template_id, design)
    if design is not None:
        palette = design.palette
    elif palette_name in PALETTES:
        palette = PALETTES[palette_name]
    else:
        raise ValueError(f"Unknown palette {palette_name!r}; choose from {', '.join(PALETTES)}")
    executable = find_edge(config)
    geometry = cover_geometry(config, book.page_count)
    html = cover_html_page(book, config, template, palette, subtitle, design)
    warnings: list[str] = []
    if template_id == "full" and check_art:
        warnings = check_full_cover(book, config, subtitle, design)
    with tempfile.TemporaryDirectory(
        prefix="puzzlebook-cover-", ignore_cleanup_errors=True
    ) as work:
        html_path = Path(work) / "cover.html"
        printed = Path(work) / "printed.pdf"
        html_path.write_text(html, encoding="utf-8")
        print_to_pdf(executable, html_path, printed)
        crop_to_cover(printed, geometry, out_path, book.title, book.author)
    return HtmlCoverBuild(out_path, template, edge_version(executable), tuple(warnings))
