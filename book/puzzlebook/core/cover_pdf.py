"""Type-only full-wrap cover PDF (FR-41, FR-42). Geometry comes from core/cover.py."""

import itertools
import math
from dataclasses import dataclass
from pathlib import Path
from random import Random

from reportlab.lib.colors import HexColor
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen.canvas import Canvas

from puzzlebook.config import Config
from puzzlebook.core.cover import CoverGeometry, cover_geometry
from puzzlebook.core.layout import POINTS_PER_INCH
from puzzlebook.core.models import BookSpec
from puzzlebook.core.pdf import register_fonts
from puzzlebook.core.seeds import ornament_seed
from puzzlebook.core.text_art import cells_across, divider, draw_text_art, pick_ornaments
from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, Rect

TITLE_MAX_PT = 54
TITLE_MIN_PT = 24  # our own floor so a long title wraps instead of shrinking to fine print
TITLE_MAX_LINES = 4
SUBTITLE_PT = 16
SUBTITLE_MAX_LINES = 3  # about 125 characters; the free space above the author holds more
AUTHOR_PT = 18
BLURB_PT = 14
SPINE_MAX_PT = 14
PADDING_PT = 24  # space between a panel's safe edge and the artwork inside it
TILE_PT = 40
TILE_GAP_PT = 8
TILE_COUNT = 6
ORNAMENT_PT = 12
FALLBACK_TILE_LETTERS = "PUZZLE"


@dataclass(frozen=True)
class Palette:
    background: str
    accent: str
    text: str  # on the background
    on_accent: str  # on the accent colour


# Design choices, not KDP rules, so they live in code rather than config.toml.
PALETTES = {
    "navy": Palette("#1B2A49", "#F2B134", "#FFFFFF", "#1B2A49"),
    "forest": Palette("#1F4D3A", "#F4E3B1", "#FFFFFF", "#1F4D3A"),
    "sunrise": Palette("#FFF4DC", "#D9480F", "#2B2B2B", "#FFFFFF"),
    "slate": Palette("#2F3640", "#4CD3C2", "#FFFFFF", "#2F3640"),
    "plum": Palette("#4A2545", "#FFC857", "#FFFFFF", "#4A2545"),
    "noir": Palette("#1E1014", "#E8742C", "#F3E6D0", "#1E1014"),
    # Bright, solid fields for the flat pop template.
    "crimson": Palette("#D7263D", "#FFD23F", "#FFFFFF", "#1B1B1E"),
    "violet": Palette("#5B2A86", "#FFC857", "#FFFFFF", "#1B1B1E"),
    "sunshine": Palette("#FFD23F", "#D7263D", "#1B1B1E", "#FFFFFF"),
}


@dataclass(frozen=True)
class CoverTexts:
    title: str
    subtitle: str | None
    author: str
    blurb: str
    spine: str


def safe_area(panel: Rect, inset_pt: float) -> Rect:
    return Rect(
        panel.x + inset_pt,
        panel.y + inset_pt,
        panel.width - 2 * inset_pt,
        panel.height - 2 * inset_pt,
    )


def back_text_area(back: Rect, inset_pt: float, barcode_margin_pt: float) -> Rect:
    """The upper part of the back panel. The lower half stays empty for KDP's barcode.

    KDP's help page states no barcode size, so the whole lower half is kept clear instead of
    hard-coding a size.
    """
    safe = safe_area(back, inset_pt)
    clear_top = back.y + back.height / 2 + barcode_margin_pt
    return Rect(safe.x, clear_top, safe.width, safe.y + safe.height - clear_top)


def fit_title(
    text: str,
    width: float,
    max_height: float,
    *,
    font: str = BOLD_FONT,
    max_pt: float = TITLE_MAX_PT,
    line_height: float = 1.2,
) -> tuple[list[str], float]:
    """Largest size from max_pt down to TITLE_MIN_PT whose wrapped lines fit the box."""
    size = max_pt
    while True:
        lines = simpleSplit(text, font, size, width)
        fits = len(lines) <= TITLE_MAX_LINES and len(lines) * size * line_height <= max_height
        if fits or size <= TITLE_MIN_PT:
            return lines, size
        size -= 2


@dataclass(frozen=True)
class TitleLine:
    text: str
    pt: float
    tracking_em: float  # letter-spacing the page prints this line with


@dataclass(frozen=True)
class StackedTitle:
    lines: tuple[TitleLine, ...]
    line_height: float  # the CSS line-height the stack was measured with


def _floor_hundredth(value: float) -> float:
    # Rounded down, never up, so a size printed with two decimals cannot spill past the box.
    return math.floor(value * 100) / 100


def _stack_candidate(
    lines: list[str],
    font: str,
    width: float,
    height: float,
    *,
    max_pt: float,
    line_height: float,
    max_line_height: float,
    max_ratio: float,
    base_tracking_em: float,
    max_extra_tracking_em: float,
    min_pt: float,
) -> tuple[float, StackedTitle] | None:
    """Size one split of the title; None when a line would fall under min_pt."""
    # CSS letter-spacing follows every character, the last one included.
    units = [stringWidth(line, font, 1) + len(line) * base_tracking_em for line in lines]
    sizes = [min(max_pt, width / unit) for unit in units]
    # Only shrink toward the smallest line: growing a line would push it past the box.
    ceiling = min(sizes) * max_ratio
    sizes = [min(size, ceiling) for size in sizes]
    stack = sum(sizes)
    if stack * line_height > height:
        shrink = height / (stack * line_height)
        sizes = [size * shrink for size in sizes]
        stack = sum(sizes)
    sizes = [_floor_hundredth(size) for size in sizes]
    if min(sizes) < min_pt:
        return None
    stack = sum(sizes)
    used_line_height = line_height
    if stack * line_height < height:
        used_line_height = min(max_line_height, max(line_height, height / stack))
    title_lines = []
    filled = 0.0
    for line, unit, size in zip(lines, units, sizes, strict=True):
        gap = width - size * unit
        extra = min(max_extra_tracking_em, max(0.0, gap / (len(line) * size)))
        extra = math.floor(extra * 1000) / 1000
        title_lines.append(TitleLine(line, size, round(base_tracking_em + extra, 3)))
        filled += size * (size * unit + extra * len(line) * size)
    evenness = min(sizes) / max(sizes)
    return filled * evenness, StackedTitle(tuple(title_lines), used_line_height)


def fit_title_stacked(
    text: str,
    width: float,
    height: float,
    *,
    font: str = BOLD_FONT,
    max_pt: float = TITLE_MAX_PT,
    line_height: float = 1.0,
    max_line_height: float = 1.15,
    max_ratio: float = 1.6,
    base_tracking_em: float = 0.01,
    max_extra_tracking_em: float = 0.15,
    min_pt: float = TITLE_MIN_PT,
) -> StackedTitle:
    """Split the title into 2 to 4 lines (or 1), each as large as the box width allows.

    A short line gets a bigger size than a long one, so the stack fills the box instead of
    leaving empty space beside "KIT". The split with the most filled area and the most even sizes
    wins; the largest line is at most max_ratio times the smallest. Glyphs are never stretched.
    A title too long for any split falls back to fit_title (one size for every line).
    """
    words = text.split()
    best: tuple[float, StackedTitle] | None = None
    for line_count in range(1, min(TITLE_MAX_LINES, len(words)) + 1):
        for cuts in itertools.combinations(range(1, len(words)), line_count - 1):
            bounds = [0, *cuts, len(words)]
            lines = [" ".join(words[start:end]) for start, end in itertools.pairwise(bounds)]
            candidate = _stack_candidate(
                lines,
                font,
                width,
                height,
                max_pt=max_pt,
                line_height=line_height,
                max_line_height=max_line_height,
                max_ratio=max_ratio,
                base_tracking_em=base_tracking_em,
                max_extra_tracking_em=max_extra_tracking_em,
                min_pt=min_pt,
            )
            # Strictly greater, so a tie keeps the first split found and the result is stable.
            if candidate and (best is None or candidate[0] > best[0]):
                best = candidate
    if best:
        return best[1]
    fallback_lines, fallback_size = fit_title(
        text, width, height, font=font, max_pt=max_pt, line_height=line_height
    )
    return StackedTitle(
        tuple(TitleLine(line, fallback_size, base_tracking_em) for line in fallback_lines),
        line_height,
    )


def _front_region(geometry: CoverGeometry, config: Config) -> tuple[Rect, Rect]:
    """The front's safe area and the title region inside it."""
    inset = config.kdp.cover.text_inside_trim_in * POINTS_PER_INCH
    front_safe = safe_area(geometry.front, inset)
    region = Rect(
        front_safe.x + PADDING_PT,
        front_safe.y + front_safe.height * 0.38,
        front_safe.width - 2 * PADDING_PT,
        front_safe.height * 0.42,
    )
    return front_safe, region


def subtitle_lines(subtitle: str, config: Config, page_count: int) -> list[str]:
    """Wrapped subtitle lines, or ValueError when they do not fit.

    The cover must show the same subtitle as the listing, so a long one is refused rather than
    cut to fewer lines.
    """
    _, region = _front_region(cover_geometry(config, page_count), config)
    register_fonts(config)
    lines = simpleSplit(subtitle, BODY_FONT, SUBTITLE_PT, region.width)
    if len(lines) > SUBTITLE_MAX_LINES:
        raise ValueError(
            f"The subtitle needs {len(lines)} lines on the cover; at most {SUBTITLE_MAX_LINES} "
            "fit. Shorten the keyword or the related terms."
        )
    return lines


def spine_font_size(
    spine_width: float,
    spine_length: float,
    clearance: float,
    text_width_per_pt: float,
    min_pt: float,
) -> float | None:
    """Size for the spine text, or None when it would drop below KDP's font minimum.

    The minimum is for body text; applying it to the spine is the cautious reading.
    """
    size = min(SPINE_MAX_PT, spine_width - 2 * clearance, spine_length / text_width_per_pt)
    return size if size >= min_pt else None


def back_blurb(
    puzzle_count: int, grid_size: int | None, page_count: int, mysteries: int = 0
) -> str:
    """Every number comes from the built book (no invented claims); `mysteries` is the number of
    story mysteries, 0 for a plain word search book."""
    grids = f" with {grid_size} x {grid_size} grids" if grid_size else ""
    if mysteries:
        return (
            f"{mysteries} mysteries in {puzzle_count} word search puzzles{grids}. "
            "Solve each mystery from the hidden clues, then the final puzzle. "
            f"Hints and solutions are at the back of the book. {page_count} pages."
        )
    return (
        f"{puzzle_count} word search puzzles{grids}. "
        f"Solutions are at the back of the book. {page_count} pages."
    )


def blurb_lines(text: str, font: str, size: float, width: float) -> list[str]:
    """Wrap the blurb, never leaving one word alone on the last line.

    A lone last word reads as a mistake on a printed cover. The fix pulls one word down from the
    line above; if that would overflow the width, the plain wrap is kept (a clean wrap beats a
    forced one).
    """
    lines = simpleSplit(text, font, size, width)
    if len(lines) < 2 or " " in lines[-1].strip():
        return lines
    *head, borrowed = lines[-2].rsplit(" ", 1) if " " in lines[-2] else ["", lines[-2]]
    if not head:
        return lines
    new_last = f"{borrowed} {lines[-1]}"
    if stringWidth(new_last, font, size) > width:
        return lines
    return [*lines[:-2], head[0], new_last]


def _fill(canvas: Canvas, color: str) -> None:
    canvas.setFillColor(HexColor(color))


def _draw_lines(canvas, lines, font, size, center_x, top_y, color) -> float:
    canvas.setFont(font, size)
    _fill(canvas, color)
    y = top_y
    for line in lines:
        y -= size
        canvas.drawCentredString(center_x, y, line)
        y -= size * 0.2
    return y


def _band(canvas, geometry, palette, region, front) -> None:
    # Runs off the right edge so the colour reaches the bleed.
    _fill(canvas, palette.accent)
    canvas.rect(
        front.x, region.y - 20, geometry.width - front.x, region.height + 40, stroke=0, fill=1
    )


def _frame(canvas, geometry, palette, region, front) -> None:
    canvas.setStrokeColor(HexColor(palette.accent))
    canvas.setLineWidth(4)
    canvas.rect(front.x + 12, front.y + 12, front.width - 24, front.height - 24, stroke=1, fill=0)


def _tiles(canvas, geometry, palette, region, front, letters: str, rng: Random) -> None:
    row_width = TILE_COUNT * TILE_PT + (TILE_COUNT - 1) * TILE_GAP_PT
    left = front.x + (front.width - row_width) / 2
    top = region.y + region.height + 30
    for index in range(TILE_COUNT):
        x = left + index * (TILE_PT + TILE_GAP_PT)
        _fill(canvas, palette.accent)
        canvas.rect(x, top, TILE_PT, TILE_PT, stroke=0, fill=1)
        canvas.setFont(BOLD_FONT, 24)
        _fill(canvas, palette.on_accent)
        canvas.drawCentredString(x + TILE_PT / 2, top + 11, rng.choice(letters))


TEMPLATES = ("band", "frame", "tiles")


def render_cover(
    book: BookSpec,
    config: Config,
    template: str,
    palette_name: str,
    subtitle: str | None,
    out_path: Path,
) -> Path:
    if template not in TEMPLATES:
        raise ValueError(f"Unknown cover template {template!r}; choose from {', '.join(TEMPLATES)}")
    if palette_name not in PALETTES:
        raise ValueError(f"Unknown palette {palette_name!r}; choose from {', '.join(PALETTES)}")
    palette = PALETTES[palette_name]
    geometry = cover_geometry(config, book.page_count)
    texts = CoverTexts(
        title=book.title,
        subtitle=subtitle,
        author=book.author,
        blurb=back_blurb(
            len(book.puzzles),
            book.params.get("size"),
            book.page_count,
            len(book.story.mysteries) if book.story else 0,
        ),
        spine=f"{book.title} - {book.author}",
    )
    register_fonts(config)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # invariant=1 keeps the bytes the same for the same inputs (NFR-2).
    # initialFontName: otherwise ReportLab lists unembedded Helvetica in the page resources.
    canvas = Canvas(
        str(out_path),
        pagesize=(geometry.width, geometry.height),
        invariant=1,
        initialFontName=BODY_FONT,
    )
    canvas.setTitle(book.title)
    canvas.setAuthor(book.author)
    _fill(canvas, palette.background)
    canvas.rect(0, 0, geometry.width, geometry.height, stroke=0, fill=1)  # reaches the bleed

    inset = config.kdp.cover.text_inside_trim_in * POINTS_PER_INCH
    front_safe, region = _front_region(geometry, config)
    if template == "band":
        _band(canvas, geometry, palette, region, geometry.front)
    elif template == "frame":
        _frame(canvas, geometry, palette, region, geometry.front)
    else:
        letters = "".join(char for char in book.title.upper() if char.isalpha())
        _tiles(
            canvas,
            geometry,
            palette,
            region,
            geometry.front,
            letters or FALLBACK_TILE_LETTERS,
            Random(book.seed),
        )

    center_x = front_safe.x + front_safe.width / 2
    title_color = palette.on_accent if template == "band" else palette.text
    lines, size = fit_title(texts.title, region.width, region.height)
    block_height = len(lines) * size * 1.2
    top = region.y + (region.height + block_height) / 2
    _draw_lines(canvas, lines, BOLD_FONT, size, center_x, top, title_color)
    if texts.subtitle:
        sub_lines = subtitle_lines(texts.subtitle, config, book.page_count)
        band_bottom = region.y - 20 if template == "band" else region.y
        _draw_lines(
            canvas, sub_lines, BODY_FONT, SUBTITLE_PT, center_x, band_bottom - 16, palette.text
        )
    _draw_lines(
        canvas,
        [texts.author],
        BOLD_FONT,
        AUTHOR_PT,
        center_x,
        front_safe.y + PADDING_PT + AUTHOR_PT,
        palette.text,
    )
    ornaments = pick_ornaments(Random(ornament_seed(book.seed)))  # matches the interior's
    rows = divider(ornaments, cells_across(region.width * 0.6, ORNAMENT_PT))
    _fill(canvas, palette.accent)
    draw_text_art(
        canvas, rows, center_x, front_safe.y + PADDING_PT + AUTHOR_PT + 34, BODY_FONT, ORNAMENT_PT
    )

    barcode_margin = config.kdp.cover.barcode_margin_in * POINTS_PER_INCH
    back_area = back_text_area(geometry.back, inset, barcode_margin)
    wrapped_blurb = blurb_lines(texts.blurb, BODY_FONT, BLURB_PT, back_area.width - 2 * PADDING_PT)
    blurb_bottom = _draw_lines(
        canvas,
        wrapped_blurb,
        BODY_FONT,
        BLURB_PT,
        back_area.x + back_area.width / 2,
        back_area.y + back_area.height - PADDING_PT,
        palette.text,
    )
    divider_top = blurb_bottom - 12
    if divider_top - ORNAMENT_PT * 2 > back_area.y:  # never into the barcode half
        _fill(canvas, palette.accent)
        rows = divider(ornaments, cells_across(back_area.width * 0.5, ORNAMENT_PT))
        draw_text_art(
            canvas, rows, back_area.x + back_area.width / 2, divider_top, BODY_FONT, ORNAMENT_PT
        )

    _draw_spine(canvas, geometry, config, texts.spine, palette)
    canvas.showPage()
    canvas.save()
    return out_path


def _draw_spine(canvas, geometry: CoverGeometry, config: Config, text: str, palette) -> None:
    if not geometry.has_spine_text:
        return
    clearance = config.kdp.cover.spine_text_clearance_in * POINTS_PER_INCH
    inset = config.kdp.cover.text_inside_trim_in * POINTS_PER_INCH
    spine = geometry.spine
    length = spine.height - 2 * inset
    size = spine_font_size(
        spine.width, length, clearance, stringWidth(text, BOLD_FONT, 1), config.kdp.fonts.min_pt
    )
    if size is None:
        return
    canvas.saveState()
    canvas.translate(spine.x + spine.width / 2, spine.y + spine.height / 2)
    canvas.rotate(-90)  # US convention: spine text reads top to bottom
    canvas.setFont(BOLD_FONT, size)
    _fill(canvas, palette.text)
    canvas.drawCentredString(0, -size * 0.35, text)
    canvas.restoreState()
