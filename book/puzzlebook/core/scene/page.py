"""Two calls per story-book page: `begin_page` before the content, `finish_page` after it.

`begin_page` lays the table and the sheet. `finish_page` holds the sheet down with an anchor (tape,
a pin or a clip, picked from the page's seed) and scatters props wherever the page's own content
left room. The content reports what it used as `reserved` rectangles, so a prop never lands on it.
"""

from collections.abc import Sequence
from dataclasses import dataclass
from random import Random

from reportlab.pdfgen.canvas import Canvas

from puzzlebook.core.layout import PageGeometry
from puzzlebook.core.scene.arrange import decor_box, draw_prop, place_props
from puzzlebook.core.scene.background import draw_sheet, draw_table, sheet_rect
from puzzlebook.core.scene.props import (
    Prop,
    draw_paper_clip,
    draw_pushpin,
    draw_tape,
)
from puzzlebook.core.scene.themes import props_for
from puzzlebook.core.seeds import decor_seed
from puzzlebook.puzzles.base import Rect

ROOMY_PROPS_MIN = 3  # singles beside the pile; an emptier page takes up to this many more
ROOMY_PROPS_EXTRA = 3
CRAMPED_PROP_COUNT = 4
NUMBER_BOX = (30, 14)  # width and height kept clear around the printed page number
TAPE = Prop("tape", draw_tape, 2.8, (30, 30))
PIN = Prop("pin", draw_pushpin, 1.0, (18, 18))
CLIP = Prop("clip", draw_paper_clip, 0.38, (12, 12))


@dataclass(frozen=True)
class SceneStyle:
    theme: str | None  # the story pack's family, e.g. "cruise"; None gives the generic props
    book_seed: int
    bleed_pt: float

    def rng(self, page_number: int, layer: str) -> Random:
        return Random(decor_seed(self.book_seed, page_number, layer))


def begin_page(canvas: Canvas, geometry: PageGeometry, page_number: int, style: SceneStyle) -> None:
    draw_table(canvas, geometry.width, geometry.height, style.rng(page_number, "table"))
    draw_sheet(canvas, geometry)


def _anchors(canvas: Canvas, geometry: PageGeometry, sheet: Rect, rng: Random) -> list[Rect]:
    """What holds the sheet to the table: tape on both top corners, a pin, or a clip."""
    top = sheet.y + sheet.height
    left, right = sheet.x, sheet.x + sheet.width
    match rng.choice(("tape", "pin", "clip")):
        case "tape":
            return [
                draw_prop(canvas, TAPE, left - 4, top + 4, TAPE.sizes[0], 42),
                draw_prop(canvas, TAPE, right + 4, top + 4, TAPE.sizes[0], -42),
            ]
        case "pin":
            return [draw_prop(canvas, PIN, geometry.center_x, top + 2, PIN.sizes[0], 0)]
        case _:
            clip_x = rng.uniform(left + sheet.width * 0.3, right - sheet.width * 0.3)
            return [draw_prop(canvas, CLIP, clip_x, top + 8, CLIP.sizes[0], rng.uniform(-8, 8))]


def finish_page(
    canvas: Canvas,
    geometry: PageGeometry,
    page_number: int,
    style: SceneStyle,
    reserved: list[Rect],
    *,
    roomy: bool,
    exclude: tuple[str, ...] = (),
    featured: Sequence[Prop] = (),
) -> list[Rect]:
    """Anchor the sheet and scatter props around `reserved`. Returns the boxes the props cover.
    `featured` props are placed first (a story puzzle's clue props, then its port motif)."""
    rng = style.rng(page_number, "props")
    anchors = _anchors(canvas, geometry, sheet_rect(geometry), rng)
    number = Rect(
        geometry.center_x - NUMBER_BOX[0] / 2,
        geometry.number_baseline_y - 3,
        NUMBER_BOX[0],
        NUMBER_BOX[1],
    )
    box = decor_box(geometry, page_number, style.bleed_pt)
    used_share = sum(rect.width * rect.height for rect in reserved) / (box.width * box.height)
    count = (
        ROOMY_PROPS_MIN + round(ROOMY_PROPS_EXTRA * (1 - min(used_share, 1)))
        if roomy
        else CRAMPED_PROP_COUNT
    )
    landed = place_props(
        canvas,
        box,
        props_for(style.theme),
        [*reserved, *anchors, number],
        rng,
        count,
        roomy,
        exclude,
        featured,
    )
    return [*anchors, *landed]
