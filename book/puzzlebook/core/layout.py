"""Page plan (FR-12): front matter, puzzles, packed solutions, padding, back matter. Pure logic."""

import math
from dataclasses import dataclass
from typing import Literal

from puzzlebook.config import DEFAULT_SCALE, Config, TypeScale
from puzzlebook.core.story_shape import StoryShape, revealed, story_page_count
from puzzlebook.puzzles.base import Rect

POINTS_PER_INCH = 72.0

PageKind = Literal[
    "title",
    "copyright",
    "howto",
    "puzzle",
    "solutions",
    "notes",
    "back",
    # Story books only (ADR 0019, item 5)
    "case_board",
    "verdict",
    "finale",
    "hints",
    "confession",
    # Only when the cases carry narrative text (ADR 0021)
    "prologue",
    "opening",
    "reveals",
    # Only for a case with a silhouette prologue (root ADR 0010)
    "prologue_scene",
    "prologue_notice",
]

FRONT_KINDS: tuple[PageKind, ...] = ("title", "copyright", "howto")
BACK_KINDS: tuple[PageKind, ...] = ("back",)
FIXED_PAGES = len(FRONT_KINDS) + len(BACK_KINDS)


@dataclass(frozen=True)
class PlannedPage:
    number: int  # 1-based, equals the printed page number
    kind: PageKind
    puzzle_indexes: tuple[int, ...] = ()  # puzzle(s) drawn on this page, in book order
    mysteries: tuple[int, ...] = ()  # 0-based mystery(ies) a story page is about


def effective_solutions_per_page(config: Config, plugin_count: int) -> int:
    """Large print replaces the plugin's count, because four per page would print small letters
    (ADR 0035)."""
    return config.layout.solutions_per_page or plugin_count


def max_puzzles(total_pages: int, solutions_per_page: int) -> int:
    """Most puzzles that fit: each needs a page plus its share of a packed solutions page."""
    room = total_pages - FIXED_PAGES
    count = max(0, room)
    while count and count + math.ceil(count / solutions_per_page) > room:
        count -= 1
    return count


def pages_for(puzzle_count: int, solutions_per_page: int) -> int:
    """Smallest even page total that holds the puzzles; KDP prints sheets of two pages."""
    needed = FIXED_PAGES + puzzle_count + math.ceil(puzzle_count / solutions_per_page)
    return needed + needed % 2


def notes_pages(puzzle_count: int, solutions_per_page: int, total_pages: int) -> int:
    """Blank pages left over; negative means the puzzles do not fit."""
    solution_pages = math.ceil(puzzle_count / solutions_per_page)
    return total_pages - FIXED_PAGES - puzzle_count - solution_pages


def plan_pages(
    puzzle_count: int,
    solutions_per_page: int,
    total_pages: int,
    story: StoryShape | None = None,
) -> list[PlannedPage]:
    """With no story the plan is the plain word search plan, page for page."""
    if total_pages % 2:
        raise ValueError(f"Total page count must be even, got {total_pages}")
    if puzzle_count < 1:
        raise ValueError("A book needs at least one puzzle")
    story_pages = story_page_count(story) if story else 0
    if story and sum(mystery.puzzle_count for mystery in story.mysteries) != puzzle_count:
        raise ValueError("The mysteries do not add up to the book's puzzles")
    solution_pages = math.ceil(puzzle_count / solutions_per_page)
    blank_pages = notes_pages(puzzle_count, solutions_per_page, total_pages) - story_pages
    if blank_pages < 0:
        needed = FIXED_PAGES + puzzle_count + solution_pages + story_pages
        raise ValueError(
            f"{puzzle_count} puzzles need {needed} pages, more than the {total_pages} planned"
        )

    kinds: list[tuple[PageKind, tuple[int, ...], tuple[int, ...]]] = [
        (kind, (), ()) for kind in FRONT_KINDS
    ]
    if story:
        if story.prologue:
            kinds.append(("prologue", (), ()))
        for number, mystery in enumerate(story.mysteries):
            first = mystery.first_puzzle
            if mystery.opening:
                kinds.append(("opening", (), (number,)))
            if mystery.prologue:
                kinds.append(("prologue_scene", (), (number,)))
                kinds.append(("prologue_notice", (), (number,)))
            kinds.append(("case_board", (), (number,)))
            kinds += [
                ("puzzle", (index,), ()) for index in range(first, first + mystery.puzzle_count)
            ]
            kinds.append(("verdict", (), (number,)))
        kinds.append(("finale", (), ()))
        everyone = list(range(len(story.mysteries)))
        per_page = story.hints_per_page
        for first in range(0, len(everyone), per_page):
            kinds.append(("hints", (), tuple(everyone[first : first + per_page])))
        solved = revealed(story)
        per_page = story.reveals_per_page
        for first in range(0, len(solved), per_page):
            kinds.append(("reveals", (), tuple(solved[first : first + per_page])))
        kinds.append(("confession", (), ()))
    else:
        kinds += [("puzzle", (index,), ()) for index in range(puzzle_count)]
    # Solutions keep puzzle order, so solution i is always findable from puzzle i.
    for first in range(0, puzzle_count, solutions_per_page):
        last = min(first + solutions_per_page, puzzle_count)
        kinds.append(("solutions", tuple(range(first, last)), ()))
    # Padding sits before the back matter so the closing page stays last.
    kinds += [("notes", (), ())] * blank_pages
    kinds += [(kind, (), ()) for kind in BACK_KINDS]
    return [
        PlannedPage(number=position, kind=kind, puzzle_indexes=indexes, mysteries=mysteries)
        for position, (kind, indexes, mysteries) in enumerate(kinds, start=1)
    ]


@dataclass(frozen=True)
class PageGeometry:
    width: float  # points, trim + bleed on the outside edge
    height: float  # points, trim + bleed on top and bottom
    content: Rect  # safe area for text and puzzles
    center_x: float  # middle of the content area, for centred text
    number_baseline_y: float  # where the printed page number sits
    # The book's point sizes (ADR 0035). Every drawing function gets the geometry, so the scale
    # rides along and no signature has to change.
    scale: TypeScale = DEFAULT_SCALE


def page_geometry(config: Config, page_number: int, total_pages: int) -> PageGeometry:
    """Page size is trim + bleed. Odd pages are rectos: gutter on the left, bleed on the right."""
    layout, kdp = config.layout, config.kdp
    gutter_in = layout.gutter_margin_in
    if gutter_in < kdp.gutter_minimum(total_pages):
        raise ValueError(
            f"layout.gutter_margin_in {gutter_in} is below KDP's minimum "
            f"{kdp.gutter_minimum(total_pages)} for {total_pages} pages"
        )
    to_points = POINTS_PER_INCH
    bleed = kdp.bleed_in * to_points
    trim_width = layout.trim_width_in * to_points
    width = trim_width + bleed
    height = layout.trim_height_in * to_points + 2 * bleed

    is_recto = page_number % 2 == 1
    trim_left = 0.0 if is_recto else bleed
    left_margin = (gutter_in if is_recto else layout.outside_margin_in) * to_points
    right_margin = (layout.outside_margin_in if is_recto else gutter_in) * to_points
    bottom = bleed + layout.bottom_margin_in * to_points
    top = height - bleed - layout.top_margin_in * to_points
    content = Rect(
        x=trim_left + left_margin,
        y=bottom,
        width=trim_width - left_margin - right_margin,
        height=top - bottom,
    )
    # Midway between KDP's minimum margin and ours, so the number stays in the safe area.
    band_middle = (kdp.min_outside_margin_with_bleed_in + layout.bottom_margin_in) / 2
    return PageGeometry(
        width=width,
        height=height,
        content=content,
        center_x=content.x + content.width / 2,
        number_baseline_y=bleed + band_middle * to_points - 3,
        scale=layout.type_scale,
    )
