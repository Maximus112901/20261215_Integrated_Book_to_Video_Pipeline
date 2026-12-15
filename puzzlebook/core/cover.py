"""Spine and full-wrap cover geometry (FR-40). Pure logic; templates draw into these panels."""

from dataclasses import dataclass

from puzzlebook.config import Config, KdpRules, SpineFactors
from puzzlebook.core.layout import POINTS_PER_INCH
from puzzlebook.puzzles.base import Rect


def spine_width_in(page_count: int, paper: str, kdp: KdpRules) -> float:
    if page_count < 1 or page_count % 2:
        raise ValueError(f"Page count must be a positive even number, got {page_count}")
    if paper not in SpineFactors.model_fields:
        raise ValueError(f"No KDP spine factor for paper {paper!r}")
    return page_count * getattr(kdp.spine_factor_in_per_page, paper)


@dataclass(frozen=True)
class CoverGeometry:
    """All values in points. Panels exclude bleed; the bleed is the border around them."""

    width: float
    height: float
    spine_width: float
    back: Rect
    spine: Rect
    front: Rect
    has_spine_text: bool  # KDP allows spine text only from a minimum page count


def cover_geometry(config: Config, page_count: int) -> CoverGeometry:
    kdp, layout = config.kdp, config.layout
    bleed = kdp.bleed_in * POINTS_PER_INCH
    trim_width = layout.trim_width_in * POINTS_PER_INCH
    trim_height = layout.trim_height_in * POINTS_PER_INCH
    spine_width = spine_width_in(page_count, layout.paper, kdp) * POINTS_PER_INCH

    def panel(left: float, width: float) -> Rect:
        return Rect(x=left, y=bleed, width=width, height=trim_height)

    return CoverGeometry(
        width=2 * bleed + 2 * trim_width + spine_width,
        height=trim_height + 2 * bleed,
        spine_width=spine_width,
        back=panel(bleed, trim_width),
        spine=panel(bleed + trim_width, spine_width),
        front=panel(bleed + trim_width + spine_width, trim_width),
        has_spine_text=page_count >= kdp.cover.spine_text_min_pages,
    )
