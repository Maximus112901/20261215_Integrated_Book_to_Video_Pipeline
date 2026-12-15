"""Seeded placement of props around a page's text.

A roomy page gets a pile (a base such as an envelope or a photo, with toppers laid over it), then a
few single props; a crowded page only gets small singles. Everything is pulled toward the page edge
so the props read as clutter on the desk, not stickers floating on the paper. Candidates come from
the page's own seed and are kept only when they overlap no reserved rectangle (text, grid, page
number), so a crowded page just gets fewer props. Props stay inside the trim box and away from the
gutter: only the table behind them runs into the bleed, so a prop is never cut by the trim or lost
in the binding.
"""

import math
from collections.abc import Sequence
from dataclasses import dataclass
from random import Random

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.core.layout import PageGeometry
from puzzlebook.core.scene.props import Prop
from puzzlebook.puzzles.base import Rect

TILT_DEGREES = 14
PROP_GAP_PT = 3
SAFE_EDGE_PT = 9  # from the trim on the outside, top and bottom: KDP's bleed
GUTTER_KEEP_PT = 18  # from the trim on the binding side
CRAMPED_GROWTH = 1.15  # on a crowded page a prop is about its smallest size
FEATURED_SHRINK = 0.55  # a wanted prop may go this far under its smallest size to fit
# Positions tried for one prop; it goes to one of the few nearest an edge. A crowded page's free
# room is a small share of the box, so most random positions land on text and many are needed.
PILE_CANDIDATES = 300
SINGLE_CANDIDATES = 80
EDGE_CHOICES = 3
PILE_NEAR_LARGEST = 0.8  # a pile's base is at least this share of the largest base that fits
TOPPERS_PER_PILE = (2, 3)
TOPPER_OFFSET = 0.45  # a topper's centre is within this share of the base's size from its centre
TOPPER_ATTEMPTS = 40


@dataclass(frozen=True)
class _Fit:
    """One prop at one size, tilt and place, already checked against what is in the way."""

    prop: Prop
    centre_x: float
    centre_y: float
    width: float
    tilt: float
    bounds: Rect


def decor_box(geometry: PageGeometry, page_number: int, bleed_pt: float) -> Rect:
    """Where props may sit: the trim box, minus a safe edge, minus more on the binding side."""
    recto = page_number % 2 == 1  # a recto has its gutter on the left, a verso on the right
    trim_left = 0.0 if recto else bleed_pt
    trim_width = geometry.width - bleed_pt
    left_keep = GUTTER_KEEP_PT if recto else SAFE_EDGE_PT
    right_keep = SAFE_EDGE_PT if recto else GUTTER_KEEP_PT
    return Rect(
        trim_left + left_keep,
        bleed_pt + SAFE_EDGE_PT,
        trim_width - left_keep - right_keep,
        geometry.height - 2 * (bleed_pt + SAFE_EDGE_PT),
    )


def rotated_bounds(centre_x: float, centre_y: float, width: float, height: float, tilt: float):
    angle = math.radians(tilt)
    bound_width = width * abs(math.cos(angle)) + height * abs(math.sin(angle))
    bound_height = width * abs(math.sin(angle)) + height * abs(math.cos(angle))
    return Rect(centre_x - bound_width / 2, centre_y - bound_height / 2, bound_width, bound_height)


def overlaps(first: Rect, second: Rect, gap: float = 0.0) -> bool:
    return not (
        first.x + first.width + gap <= second.x
        or second.x + second.width + gap <= first.x
        or first.y + first.height + gap <= second.y
        or second.y + second.height + gap <= first.y
    )


def _inside(inner: Rect, outer: Rect) -> bool:
    return (
        inner.x >= outer.x
        and inner.y >= outer.y
        and inner.x + inner.width <= outer.x + outer.width
        and inner.y + inner.height <= outer.y + outer.height
    )


def _edge_distance(bounds: Rect, box: Rect) -> float:
    return min(
        bounds.x - box.x,
        box.x + box.width - bounds.x - bounds.width,
        bounds.y - box.y,
        box.y + box.height - bounds.y - bounds.height,
    )


def draw_prop(
    canvas: Canvas, prop: Prop, centre_x: float, centre_y: float, width: float, tilt: float
) -> Rect:
    """Draws one prop centred on a point, tilted; returns the box it covers on the page."""
    height = width / prop.aspect
    canvas.saveState()
    canvas.translate(centre_x, centre_y)
    canvas.rotate(tilt)
    prop.draw(canvas, width, height)
    canvas.restoreState()
    return rotated_bounds(centre_x, centre_y, width, height, tilt)


def _fit_anywhere(
    box: Rect, prop: Prop, width: float, obstacles: Sequence[Rect], rng: Random
) -> _Fit | None:
    """The prop at a random tilt and place in `box`, or None if it overlaps an obstacle."""
    tilt = rng.uniform(-TILT_DEGREES, TILT_DEGREES)
    reach = rotated_bounds(0, 0, width, width / prop.aspect, tilt)
    if reach.width > box.width or reach.height > box.height:
        return None
    centre_x = rng.uniform(box.x + reach.width / 2, box.x + box.width - reach.width / 2)
    centre_y = rng.uniform(box.y + reach.height / 2, box.y + box.height - reach.height / 2)
    bounds = rotated_bounds(centre_x, centre_y, width, width / prop.aspect, tilt)
    if any(overlaps(bounds, other, PROP_GAP_PT) for other in obstacles):
        return None
    return _Fit(prop, centre_x, centre_y, width, tilt, bounds)


def _nearest_edge(fits: list[_Fit], box: Rect, rng: Random) -> _Fit | None:
    """One of the few fits closest to the box's edge: clutter gathers at the desk's rim."""
    if not fits:
        return None
    fits = sorted(fits, key=lambda fit: _edge_distance(fit.bounds, box))
    return rng.choice(fits[:EDGE_CHOICES])


def _fit_featured(
    box: Rect, prop: Prop, obstacles: Sequence[Rect], rng: Random, roomy: bool
) -> _Fit | None:
    """A wanted prop in the large half of its size range, then at its smallest, then shrunk to
    FEATURED_SHRINK of that: a puzzle page's free strip is thin, and a clue prop the page cannot
    show at all would defeat its purpose (a prop is never made larger than the room allows)."""
    smallest, largest = prop.sizes
    ranges = (
        ((smallest + largest) / 2, largest) if roomy else (smallest, smallest * CRAMPED_GROWTH),
        (smallest, smallest),
        (smallest * FEATURED_SHRINK, smallest * FEATURED_SHRINK),
    )
    for low, high in ranges:
        fits = []
        for _attempt in range(SINGLE_CANDIDATES):
            fit = _fit_anywhere(box, prop, rng.uniform(low, high), obstacles, rng)
            if fit:
                fits.append(fit)
        chosen = _nearest_edge(fits, box, rng)
        if chosen:
            return chosen
    return None


def _draw_fit(canvas: Canvas, fit: _Fit) -> Rect:
    return draw_prop(canvas, fit.prop, fit.centre_x, fit.centre_y, fit.width, fit.tilt)


def _place_pile(
    canvas: Canvas, box: Rect, pool: Sequence[Prop], obstacles: Sequence[Rect], rng: Random
) -> list[_Fit]:
    """A large base near an edge with toppers laid over it, apart from each other."""
    bases = [prop for prop in pool if prop.role == "base"]
    toppers = [prop for prop in pool if prop.role == "topper"]
    fits = []
    for _ in range(PILE_CANDIDATES):
        prop = rng.choice(bases) if bases else None
        if prop is None:
            return []
        smallest, largest = prop.sizes
        width = smallest + (largest - smallest) * math.sqrt(rng.random())  # leans large
        fit = _fit_anywhere(box, prop, width, obstacles, rng)
        if fit:
            fits.append(fit)
    if not fits:
        return []
    biggest = max(fit.width / fit.prop.sizes[1] for fit in fits)
    fits = [fit for fit in fits if fit.width / fit.prop.sizes[1] >= PILE_NEAR_LARGEST * biggest]
    base = _nearest_edge(fits, box, rng)
    _draw_fit(canvas, base)
    pile = [base]
    laid: list[Rect] = []  # the toppers so far; the base is meant to be overlapped, they are not
    used = {base.prop.name}
    for _ in range(rng.randint(*TOPPERS_PER_PILE)):
        for _attempt in range(TOPPER_ATTEMPTS):
            topper = rng.choice(toppers) if toppers else None
            if topper is None or topper.name in used:
                continue
            smallest, largest = topper.sizes
            width = rng.uniform(smallest, max(smallest, min(largest, base.width * 0.6)))
            tilt = rng.uniform(-TILT_DEGREES, TILT_DEGREES)
            reach = base.width * TOPPER_OFFSET
            centre_x = base.centre_x + rng.uniform(-reach, reach)
            centre_y = base.centre_y + rng.uniform(-reach, reach) / base.prop.aspect
            bounds = rotated_bounds(centre_x, centre_y, width, width / topper.aspect, tilt)
            if (
                not _inside(bounds, box)
                or any(overlaps(bounds, other) for other in obstacles)
                or any(overlaps(bounds, other, PROP_GAP_PT) for other in laid)
            ):
                continue
            fit = _Fit(topper, centre_x, centre_y, width, tilt, bounds)
            _draw_fit(canvas, fit)
            pile.append(fit)
            laid.append(bounds)
            used.add(topper.name)
            break
    return pile


def place_props(
    canvas: Canvas,
    box: Rect,
    pool: Sequence[Prop],
    reserved: Sequence[Rect],
    rng: Random,
    count: int,
    roomy: bool,
    exclude: Sequence[str] = (),
    featured: Sequence[Prop] = (),
) -> list[Rect]:
    """Draws `featured` props, a pile (roomy pages only) and up to `count` single props into `box`.

    Returns the box of each piece drawn. `exclude` names props the page already shows as an icon.
    A roomy page may take a single at any size in its range, and leaves the bases to the pile;
    a crowded page only at the small end, because its free space is a thin strip around the sheet.
    `featured` props (the ones a puzzle's clue calls for) go first so the fill cannot crowd them
    out; one that finds no room is dropped, never drawn over text.
    """
    pool = [prop for prop in pool if prop.name not in exclude]
    obstacles = list(reserved)
    landed: list[Rect] = []
    used: set[str] = set()
    for prop in featured:
        if prop.name in used or prop.name in exclude:
            continue
        chosen = _fit_featured(box, prop, obstacles, rng, roomy)
        if chosen:
            landed.append(_draw_fit(canvas, chosen))
            obstacles.append(chosen.bounds)
            used.add(prop.name)
    if roomy:
        for fit in _place_pile(canvas, box, pool, obstacles, rng):
            landed.append(fit.bounds)
            obstacles.append(fit.bounds)
            used.add(fit.prop.name)
    singles = [prop for prop in pool if prop.role != "base"] if roomy else pool
    for _ in range(count):
        fits = []
        for _attempt in range(SINGLE_CANDIDATES):
            prop = rng.choice(singles)
            if prop.name in used:
                continue
            smallest, largest = prop.sizes
            width = rng.uniform(smallest, largest if roomy else smallest * CRAMPED_GROWTH)
            fit = _fit_anywhere(box, prop, width, obstacles, rng)
            if fit:
                fits.append(fit)
        chosen = _nearest_edge(fits, box, rng)
        if chosen:
            landed.append(_draw_fit(canvas, chosen))
            obstacles.append(chosen.bounds)
            used.add(chosen.prop.name)
    return landed
