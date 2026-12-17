"""Interior PDF assembly with ReportLab (FR-12, NFR-1, NFR-2)."""

from collections.abc import Mapping
from contextlib import nullcontext
from pathlib import Path
from random import Random

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfbase.ttfonts import TTFont

from puzzlebook.config import Config
from puzzlebook.core.detective_style import (
    centred_left,
    draw_magnifier,
    draw_tab_heading,
    tab_height_pt,
)
from puzzlebook.core.layout import (
    POINTS_PER_INCH,
    PageGeometry,
    PlannedPage,
    effective_solutions_per_page,
    page_geometry,
)
from puzzlebook.core.line_floor import LineFloorCanvas
from puzzlebook.core.models import BookSpec
from puzzlebook.core.paths import ASSETS_DIR
from puzzlebook.core.scene import (
    TAG_PROPS,
    Prop,
    SceneStyle,
    begin_page,
    draw_red_underline,
    finish_page,
    port_motif,
    text_floor,
)
from puzzlebook.core.scene.svg_art import VectorArt
from puzzlebook.core.seeds import ornament_seed
from puzzlebook.core.story_pages import (
    beat_band_height,
    beat_card_height,
    beat_card_text_width,
    draw_beat,
    draw_beat_card,
    draw_case_board,
    draw_confession,
    draw_finale,
    draw_hints,
    draw_howto,
    draw_opening,
    draw_prologue,
    draw_prologue_notice,
    draw_prologue_scene,
    draw_reveals,
    draw_verdict,
    fit_beat,
    puzzle_note,
    short_puzzle_note,
)
from puzzlebook.core.story_shape import mystery_of
from puzzlebook.core.text_art import (
    Ornaments,
    cells_across,
    diamond,
    divider,
    draw_text_art,
    pick_ornaments,
)
from puzzlebook.core.type_floor import FloorCanvas
from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, Puzzle, PuzzleType, Rect

FONT_DIR = ASSETS_DIR / "fonts"
# Point sizes come from the book's TypeScale, which rides on the page geometry (ADR 0035).
SOLUTION_LABEL_GAP_PT = 4  # room under a solution label, below the grid
DIVIDER_SHARE = 0.6  # a divider spans this share of the text width
SOLUTION_COLUMNS = 2
FRAMED_HEAD_GAP_PT = 16  # under the heading of a large print puzzle or solution page
FRAMED_CARD_GAP_PT = 8
SOLUTION_GAP_PT = 18
TITLE_ICON_PT = 56  # magnifier on a story book's title and closing pages


def register_fonts(config: Config) -> None:
    # Embedded TrueType only: ReportLab's built-in Helvetica is not embedded and KDP's
    # Previewer rejects unembedded fonts.
    for alias, name in (
        (BODY_FONT, config.layout.font_regular),
        (BOLD_FONT, config.layout.font_bold),
    ):
        if alias not in pdfmetrics.getRegisteredFontNames():
            pdfmetrics.registerFont(TTFont(alias, str(FONT_DIR / f"{name}.ttf")))


def _small_text(canvas):
    """Page numbers and the copyright line use the small floor on a large print book."""
    return canvas.small_text() if isinstance(canvas, FloorCanvas) else nullcontext()


def _centered_lines(canvas, text, font, size, geometry, top_y, line_gap=1.25) -> float:
    canvas.setFont(font, size)
    y = top_y
    for line in simpleSplit(text, font, size, geometry.content.width):
        canvas.drawCentredString(geometry.center_x, y, line)
        y -= size * line_gap
    return y


def _paragraph(canvas, text, geometry, top_y, size=None) -> float:
    size = size or geometry.scale.body_pt
    canvas.setFont(BODY_FONT, size)
    y = top_y
    for line in simpleSplit(text, BODY_FONT, size, geometry.content.width):
        canvas.drawString(geometry.content.x, y, line)
        y -= size * 1.5
    return y - size * 0.75


def _divider(canvas, ornaments: Ornaments, geometry: PageGeometry, top_y: float) -> float:
    size = geometry.scale.ornament_pt
    cells = cells_across(geometry.content.width * DIVIDER_SHARE, size)
    rows = divider(ornaments, cells)
    return draw_text_art(canvas, rows, geometry.center_x, top_y, BODY_FONT, size)


def _draw_title_page(
    canvas, book: BookSpec, geometry: PageGeometry, ornaments, pen: Random | None = None
) -> list[Rect]:
    """Draws the title page; returns the rectangles its text and icon used."""
    content = geometry.content
    top = content.y + content.height
    used = []
    if book.story:
        used.append(
            draw_magnifier(
                canvas,
                content,
                centred_left(geometry, TITLE_ICON_PT),
                top - content.height * 0.1 - TITLE_ICON_PT,
                TITLE_ICON_PT,
            )
        )
    title_top = top - content.height * 0.3
    title_pt = geometry.scale.title_pt
    y = _centered_lines(canvas, book.title, BOLD_FONT, title_pt, geometry, title_top)
    if pen is not None:  # a red-pen underline beneath the last line of the title
        last_line = simpleSplit(book.title, BOLD_FONT, title_pt, content.width)[-1]
        half = stringWidth(last_line, BOLD_FONT, title_pt) / 2
        draw_red_underline(
            canvas,
            max(content.x, geometry.center_x - half),
            min(content.x + content.width, geometry.center_x + half),
            y + title_pt * 1.25 - 7,
            pen,
        )
    y = _centered_lines(canvas, book.author, BODY_FONT, geometry.scale.author_pt, geometry, y - 24)
    bottom = max(_divider(canvas, ornaments, geometry, y - 12), content.y)
    used.append(Rect(content.x, bottom, content.width, title_top + title_pt - bottom))
    return used


def _draw_copyright_page(canvas, book: BookSpec, geometry: PageGeometry) -> list[Rect]:
    text = book.copyright_text or f"Copyright © {book.author}. All rights reserved."
    first_line = geometry.content.y + 120
    small = geometry.scale.small_pt
    # The copyright line is not reading text, so a large print book gives it its own, lower floor.
    with _small_text(canvas):
        bottom = _paragraph(canvas, text, geometry, first_line, size=small)
    content = geometry.content
    return [Rect(content.x, bottom, content.width, first_line + small - bottom)]


def _draw_howto_page(canvas, geometry, plan: list[PlannedPage]) -> None:
    top = geometry.content.y + geometry.content.height
    heading = geometry.scale.heading_pt
    canvas.setFont(BOLD_FONT, heading)
    canvas.drawString(geometry.content.x, top - heading, "How to Play")
    first_solutions = next(page.number for page in plan if page.kind == "solutions")
    y = top - heading - 28
    y = _paragraph(canvas, "Find every word in the list below each grid.", geometry, y)
    y = _paragraph(
        canvas, "Words are hidden in straight lines. They can share letters.", geometry, y
    )
    y = _paragraph(canvas, "Circle each word as you find it.", geometry, y)
    _paragraph(canvas, f"Solutions start on page {first_solutions}.", geometry, y)


def large_print_beat_problem(text: str, config: Config) -> str | None:
    """Why a beat cannot print on this large print book's page, or None (ADR 0035)."""
    layout = config.layout
    if layout.type_floor is None:  # not a large print book; its build keeps its own check
        return None
    register_fonts(config)
    width_in = layout.trim_width_in - layout.gutter_margin_in - layout.outside_margin_in
    try:
        width = beat_card_text_width(width_in * POINTS_PER_INCH)
        fit_beat(text, width, layout.type_scale)
    except ValueError as error:
        return str(error)
    return None


def _draw_puzzle_page(
    canvas,
    plugin,
    puzzle: Puzzle,
    number: int,
    subtheme: str,
    geometry,
    note: str | None = None,
    tabbed: bool = False,
    beat: str | None = None,
) -> Rect:
    """Draws a puzzle page and returns the box the plugin drew in."""
    content = geometry.content
    scale = geometry.scale
    heading = scale.heading_pt
    top = content.y + content.height
    if tabbed:  # story books: the heading sits on a file tab, in the same band as the plain one
        draw_tab_heading(canvas, geometry, f"Puzzle {number}", size=heading)
    else:
        canvas.setFont(BOLD_FONT, heading)
        canvas.drawString(content.x, top - heading, f"Puzzle {number}")
    canvas.setFont(BODY_FONT, scale.subheading_pt)
    canvas.drawRightString(content.x + content.width, top - heading, subtheme)
    header = heading + 22
    if note:  # story books: where this puzzle's letter goes in the final puzzle
        canvas.setFont(BODY_FONT, scale.note_pt)
        # Below the tab's rule when there is one; the header height is the same either way.
        # A large note needs more drop, or its capitals touch the tab's rule.
        note_drop = tab_height_pt(heading) + max(12, scale.note_pt + 2) if tabbed else heading + 14
        canvas.drawString(content.x, top - note_drop, note)
        header += scale.note_pt + 6
    if beat:  # story books with narrative: one line of story under the note, above the grid
        beat_top = top - header + 4
        draw_beat(canvas, beat, content.x, beat_top, content.width, scale)
        header += beat_band_height(scale)
    box = Rect(content.x, content.y, content.width, content.height - header)
    plugin.render(puzzle, canvas, box, False)
    return box


def _titled(puzzle: Puzzle, subtheme: str, **extra) -> Puzzle:
    """The puzzle with what the large print page adds to its parameters."""
    return puzzle.model_copy(update={"params": {**puzzle.params, "list_title": subtheme, **extra}})


def _framed_header(geometry: PageGeometry, beats: list[str] | None) -> tuple[float, float]:
    """The heights of the story card and of everything above the plugin's box."""
    scale = geometry.scale
    header = scale.heading_pt + FRAMED_HEAD_GAP_PT
    card = beat_card_height(beats, geometry.content.width, scale) if beats else 0.0
    if card:
        header += card + FRAMED_CARD_GAP_PT
    return card, header


def _framed_box(geometry: PageGeometry, header: float) -> Rect:
    content = geometry.content
    return Rect(content.x, content.y, content.width, content.height - header)


def _grid_side(
    plugin,
    puzzles: list[Puzzle],
    group: range,
    book: BookSpec,
    geometry: PageGeometry,
    beats: list[str] | None,
) -> float:
    """The largest grid that fits every puzzle page of `group` (one mystery, or the whole book
    when there is no story), so those pages match."""
    box = _framed_box(geometry, _framed_header(geometry, beats)[1])
    return min(
        plugin.framed_side(_titled(puzzles[i], book.puzzles[i].subtheme), box) for i in group
    )


def _draw_framed_puzzle_page(
    canvas,
    plugin,
    puzzle: Puzzle,
    index: int,
    book: BookSpec,
    geometry: PageGeometry,
    side: float,
    beats: list[str] | None,
    beat: str | None,
) -> None:
    """The large print puzzle page, with its grid `side` points wide."""
    content = geometry.content
    scale = geometry.scale
    baseline = content.y + content.height - scale.heading_pt
    card, header = _framed_header(geometry, beats)
    if book.story:
        draw_tab_heading(canvas, geometry, f"Puzzle {index + 1}", size=scale.heading_pt)
        canvas.setFont(BODY_FONT, scale.note_pt)
        note = short_puzzle_note(*book.story.boxes[index])
        canvas.drawRightString(content.x + content.width, baseline, note)
    else:
        _draw_heading_page(canvas, geometry, f"Puzzle {index + 1}")
    if beat:
        card_top = baseline - FRAMED_HEAD_GAP_PT
        draw_beat_card(canvas, beat, content.x, card_top, content.width, card, scale)
    titled = _titled(puzzle, book.puzzles[index].subtheme, grid_pt=side)
    plugin.render(titled, canvas, _framed_box(geometry, header), False)


def _draw_framed_solution_page(
    canvas, plugin, puzzle: Puzzle, index: int, geometry: PageGeometry, tabbed: bool
) -> None:
    heading = geometry.scale.heading_pt
    text = f"Solution: Puzzle {index + 1}"
    if tabbed:
        draw_tab_heading(canvas, geometry, text, size=heading)
    else:
        _draw_heading_page(canvas, geometry, text)
    box = _framed_box(geometry, heading + FRAMED_HEAD_GAP_PT)
    plugin.render(puzzle, canvas, box, True)


def _below_text(plugin, puzzle: Puzzle, box: Rect, geometry: PageGeometry) -> Rect:
    """The content down to the puzzle's lowest text, found by drawing it on a scratch page."""
    content = geometry.content
    floor = text_floor(
        lambda scratch: plugin.render(puzzle, scratch, box, False),
        geometry.width,
        geometry.height,
        content.y,
    )
    return Rect(content.x, floor, content.width, content.y + content.height - floor)


def _underline_subtheme(canvas, geometry, number: int, subtheme: str, pen: Random) -> None:
    """A red-pen underline under the sub-theme, kept clear of the heading tab beside it."""
    content = geometry.content
    scale = geometry.scale
    right = content.x + content.width
    tab_end = content.x + stringWidth(f"Puzzle {number}", BOLD_FONT, scale.heading_pt) + 16
    left = max(right - stringWidth(subtheme, BODY_FONT, scale.subheading_pt), tab_end + 8)
    top = content.y + content.height
    draw_red_underline(canvas, left, right, top - scale.heading_pt - 4, pen)


def _draw_solutions_page(
    canvas, plugin, puzzles: list[Puzzle], indexes, geometry, per_page: int
) -> None:
    content = geometry.content
    heading = geometry.scale.heading_pt
    label = geometry.scale.solution_label_pt
    top = content.y + content.height
    canvas.setFont(BOLD_FONT, heading)
    canvas.drawString(content.x, top - heading, "Solutions")
    area_height = content.height - heading - 22
    columns = min(SOLUTION_COLUMNS, per_page)  # one per page uses the whole width
    rows = -(-per_page // columns)
    cell_width = (content.width - SOLUTION_GAP_PT * (columns - 1)) / columns
    cell_height = (area_height - SOLUTION_GAP_PT * (rows - 1)) / rows
    area_top = top - heading - 22
    for slot, puzzle_index in enumerate(indexes):
        row, col = divmod(slot, columns)
        left = content.x + col * (cell_width + SOLUTION_GAP_PT)
        cell_top = area_top - row * (cell_height + SOLUTION_GAP_PT)
        canvas.setFont(BOLD_FONT, label)
        canvas.drawString(left, cell_top - label, f"Puzzle {puzzle_index + 1}")
        box = Rect(
            left, cell_top - cell_height, cell_width, cell_height - (label + SOLUTION_LABEL_GAP_PT)
        )
        plugin.render(puzzles[puzzle_index], canvas, box, True)


def _draw_heading_page(canvas, geometry, heading: str, body: str | None = None) -> float:
    top = geometry.content.y + geometry.content.height
    size = geometry.scale.heading_pt
    canvas.setFont(BOLD_FONT, size)
    canvas.drawString(geometry.content.x, top - size, heading)
    y = top - size - 28
    if body:
        y = _paragraph(canvas, body, geometry, y)
    return y


def render_interior(
    book: BookSpec,
    puzzles: list[Puzzle],
    plugin: PuzzleType,
    plan: list[PlannedPage],
    config: Config,
    out_path: Path,
    tag_art: Mapping[str, Prop] | None = None,
    case_art: Mapping[int, VectorArt] | None = None,
    scene_art: Mapping[int, VectorArt] | None = None,
) -> None:
    """`tag_art` replaces the code drawing of the prop tags it names. `case_art` puts a picture on
    the opening page of the 1-based mysteries it names (ADR 0024) and `scene_art` a scene
    (ADR 0029); no mystery is in both.
    """
    register_fonts(config)
    tag_props = {**TAG_PROPS, **(tag_art or {})}
    # invariant=1 fixes the dates and document id, so the same book gives the same bytes (NFR-2).
    # initialFontName: ReportLab otherwise lists unembedded Helvetica in every page's resources.
    floor = config.layout.type_floor
    drawing = {
        "invariant": 1,
        "initialFontName": BODY_FONT,
        "min_line_pt": config.kdp.preflight.min_line_pt,
    }
    # Only a large print book gets the canvas that also checks text sizes.
    canvas = (
        FloorCanvas(str(out_path), floor=floor, **drawing)
        if floor
        else LineFloorCanvas(str(out_path), **drawing)
    )
    per_page = effective_solutions_per_page(config, plugin.solutions_per_page)
    canvas.setTitle(book.title)
    canvas.setAuthor(book.author)
    total = len(plan)
    ornaments = pick_ornaments(Random(ornament_seed(book.seed)))
    story = book.story
    # A large print word search has its own page design; `generate_puzzles` sets `framed`.
    framed = bool(puzzles) and bool(puzzles[0].params.get("framed"))
    style = (
        SceneStyle(book.scene_theme, book.seed, config.kdp.bleed_in * POINTS_PER_INCH)
        if story
        else None
    )
    grid_sides: dict[int, float] = {}  # by a group's first puzzle (large print only)
    first_page = {}  # page kind -> its first page number, for "starts on page N" lines
    for page in plan:
        first_page.setdefault(page.kind, page.number)
    for page in plan:
        geometry = page_geometry(config, page.number, total)
        canvas.setPageSize((geometry.width, geometry.height))
        if style:
            begin_page(canvas, geometry, page.number, style)
        # What the page's own content used, so the desk scene's props land only in what is left.
        # A crowded page reserves its whole content area and keeps only the strip around it.
        reserved = [geometry.content]
        roomy = False
        featured = []  # props the page's own story calls for, placed before the seeded fill
        match page.kind:
            case "title":
                pen = style.rng(page.number, "pen") if style else None
                reserved, roomy = _draw_title_page(canvas, book, geometry, ornaments, pen), True
            case "copyright":
                reserved, roomy = _draw_copyright_page(canvas, book, geometry), True
            case "howto" if story:
                reserved = draw_howto(
                    canvas, geometry, first_page["solutions"], first_page["hints"], story.wording
                )
                roomy = True
            case "howto":
                _draw_howto_page(canvas, geometry, plan)
            case "puzzle":
                index = page.puzzle_indexes[0]
                note = puzzle_note(*story.boxes[index]) if story else None
                beat = beats = None
                group = range(len(puzzles))
                located = mystery_of(story, index) if story else None
                if located:
                    number, mystery = located
                    offset = index - mystery.first_puzzle
                    end = mystery.first_puzzle + mystery.puzzle_count
                    group = range(mystery.first_puzzle, end)
                    if mystery.beats:
                        beats, beat = mystery.beats, mystery.beats[offset]
                    if mystery.puzzle_tags:
                        # An unknown tag is skipped: a pack may name art this build does not have.
                        featured = [
                            tag_props[tag]
                            for tag in mystery.puzzle_tags[offset]
                            if tag in tag_props
                        ]
                        motif = port_motif(style.theme, style.book_seed, number)
                        if motif:
                            featured.append(motif)
                if framed:
                    if group.start not in grid_sides:
                        grid_sides[group.start] = _grid_side(
                            plugin, puzzles, group, book, geometry, beats
                        )
                    side = grid_sides[group.start]
                    _draw_framed_puzzle_page(
                        canvas, plugin, puzzles[index], index, book, geometry, side, beats, beat
                    )
                else:
                    box = _draw_puzzle_page(
                        canvas,
                        plugin,
                        puzzles[index],
                        index + 1,
                        book.puzzles[index].subtheme,
                        geometry,
                        note,
                        tabbed=story is not None,
                        beat=beat,
                    )
                if style and not framed:
                    _underline_subtheme(
                        canvas,
                        geometry,
                        index + 1,
                        book.puzzles[index].subtheme,
                        style.rng(page.number, "pen"),
                    )
                    # Props may use the room under the word list, which the plugin does not report.
                    reserved = [_below_text(plugin, puzzles[index], box, geometry)]
                    roomy = True
            case "prologue":
                reserved, roomy = draw_prologue(canvas, geometry, story), True
            case "opening":
                number = page.mysteries[0]
                reserved = draw_opening(
                    canvas,
                    geometry,
                    story.mysteries[number],
                    number + 1,
                    story.wording,
                    (case_art or {}).get(number + 1),
                    (scene_art or {}).get(number + 1),
                )
                roomy = True
            case "prologue_scene":
                number = page.mysteries[0]
                reserved = draw_prologue_scene(
                    canvas, geometry, story.mysteries[number], number + 1, story.wording
                )
                roomy = False
            case "prologue_notice":
                number = page.mysteries[0]
                reserved = draw_prologue_notice(
                    canvas, geometry, story.mysteries[number], number + 1, story.wording
                )
                roomy = False
            case "reveals":
                reserved, roomy = draw_reveals(canvas, geometry, story, page.mysteries), True
            case "case_board":
                number = page.mysteries[0]
                reserved = draw_case_board(
                    canvas, geometry, story.mysteries[number], number + 1, story.wording
                )
                roomy = True
            case "verdict":
                number = page.mysteries[0]
                reserved = draw_verdict(
                    canvas,
                    geometry,
                    story.mysteries[number],
                    number + 1,
                    first_page["hints"],
                    story.wording,
                )
                roomy = True
            case "finale":
                reserved, roomy = draw_finale(canvas, geometry, story), True
            case "hints":
                reserved, roomy = draw_hints(canvas, geometry, story, page.mysteries), True
            case "confession":
                reserved, roomy = draw_confession(canvas, geometry, story), True
            case "solutions" if framed and per_page == 1:
                index = page.puzzle_indexes[0]
                tabbed = story is not None
                puzzle = puzzles[index]
                _draw_framed_solution_page(canvas, plugin, puzzle, index, geometry, tabbed)
            case "solutions":
                _draw_solutions_page(
                    canvas, plugin, puzzles, page.puzzle_indexes, geometry, per_page
                )
            case "notes":
                y = _draw_heading_page(canvas, geometry, "Notes")
                _divider(canvas, ornaments, geometry, y + 8)
            case "back":
                y = _draw_heading_page(
                    canvas,
                    geometry,
                    "Thank You",
                    "Thank you for solving this book. If you enjoyed it, a short review "
                    "helps other puzzle lovers find it.",
                )
                rows = diamond(ornaments, 3)
                below = draw_text_art(
                    canvas, rows, geometry.center_x, y - 12, BODY_FONT, geometry.scale.ornament_pt
                )
                if story:
                    icon = draw_magnifier(
                        canvas,
                        geometry.content,
                        centred_left(geometry, TITLE_ICON_PT),
                        below - 24 - TITLE_ICON_PT,
                        TITLE_ICON_PT,
                    )
                    content = geometry.content
                    body = Rect(content.x, below, content.width, content.y + content.height - below)
                    reserved, roomy = [body, icon], True
        if page.kind not in ("title", "copyright"):
            canvas.setFont(BODY_FONT, geometry.scale.small_pt)
            with _small_text(canvas):
                canvas.drawCentredString(
                    geometry.center_x, geometry.number_baseline_y, str(page.number)
                )
        if style:
            # Icons the page already draws are not repeated as props beside them.
            icons = {"title": "magnifier", "back": "magnifier", "howto": "fingerprint"}
            icons["finale"] = "fingerprint"
            exclude = (icons[page.kind],) if page.kind in icons else ()
            finish_page(
                canvas,
                geometry,
                page.number,
                style,
                reserved,
                roomy=roomy,
                exclude=exclude,
                featured=featured,
            )
        canvas.showPage()
    canvas.save()
