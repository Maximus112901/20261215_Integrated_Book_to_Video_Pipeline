"""Draws the pages that belong to a story book, not to one puzzle (ADR 0019, item 5).

Everything comes from `StoryShape`, plain data, so this module imports no plugin and no story pack.
The wording comes from `StoryShape.wording` (a pack's [pages] section, or the built-in text).
Nothing is clipped: a page that would overflow raises, because a cut-off hint is worse than a
refused build.
"""

from dataclasses import replace

from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

from puzzlebook.config import DEFAULT_SCALE, TypeScale
from puzzlebook.core.detective_style import (
    STAMP_PAD_PT,
    STAMP_PT,
    centred_left,
    draw_band_stamp,
    draw_fingerprint,
    draw_stamp,
    draw_tab_heading,
)
from puzzlebook.core.layout import PageGeometry
from puzzlebook.core.scene.svg_art import VectorArt
from puzzlebook.core.silhouette import draw_silhouette
from puzzlebook.core.story_shape import StoryMystery, StoryShape, StoryWording
from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, Rect

# Point sizes come from the book's TypeScale (ADR 0035), carried on the page geometry.
LINE_GAP = 1.4
FINALE_COLUMNS = 10
FINALE_BOX_PT = 30  # at the default scale; larger type grows the box (see `_finale_box_pt`)
FINALE_GAP_PT = 6
LOG_LINE_PT = 20
ICON_PT = 64  # spot icon at the foot of the how-to and final puzzle pages
DEFAULT_WORDING = StoryWording()
BEAT_LEADING = 1.25
BEAT_GAP_PT = 4
BEAT_CARD_PAD_PT = 12  # inside the large print story card, each side
PICTURE_MAX_PT = 216  # a case picture's longest side, 3 in
PICTURE_MIN_PT = 108  # below this the page is refused: too small to read as a picture
PICTURE_GAP_PT = 12
# A case scene (ADR 0029) is 4:3 and takes more of the opening page than a single object.
SCENE_MAX_WIDTH_PT = 360  # 5 in
SCENE_MAX_HEIGHT_PT = 270  # 3.75 in
SCENE_MIN_WIDTH_PT = 252  # 3.5 in; below this the page is refused


def short_puzzle_note(letter_position: int, box: int) -> str:
    """The large print page's note, short enough to sit beside the heading."""
    return f"Final puzzle: clue letter {letter_position} goes in box {box}"


def puzzle_note(letter_position: int, box: int) -> str:
    return f"Final puzzle: letter {letter_position} of the hidden clue goes in box {box}."


def _top(geometry: PageGeometry) -> float:
    return geometry.content.y + geometry.content.height


def _heading(canvas, geometry: PageGeometry, text: str) -> float:
    """Draws the page heading on its file tab and returns the y where the body starts."""
    return draw_tab_heading(canvas, geometry, text, size=geometry.scale.heading_pt)


def _body_used(geometry: PageGeometry, body_bottom: float) -> Rect:
    """The full-width band from the page top down to where the body text ended."""
    floor = max(body_bottom, geometry.content.y)
    return Rect(geometry.content.x, floor, geometry.content.width, _top(geometry) - floor)


def _stamp_below(canvas, geometry: PageGeometry, text: str, body_bottom: float) -> Rect:
    """A stamp in the bottom right corner; refuses to overlap the body that ends at body_bottom."""
    content = geometry.content
    size = geometry.scale.stamp_pt
    width = stringWidth(text, BOLD_FONT, size) + 2 * STAMP_PAD_PT
    bounds = draw_stamp(
        canvas,
        content,
        text,
        content.x + content.width - width / 2 - 4,
        content.y + 20 * size / STAMP_PT,
        size=size,
    )
    if bounds.y + bounds.height > body_bottom:
        raise ValueError(f"The page does not have room for the {text!r} stamp")
    return bounds


def _icon_below(canvas, geometry: PageGeometry, draw, body_bottom: float, size: float) -> Rect:
    """A spot icon centred at the foot of the page; refuses to overlap the body."""
    content = geometry.content
    bottom = content.y + 8
    if bottom + size > body_bottom:
        raise ValueError("The page does not have room for its icon")
    return draw(canvas, content, centred_left(geometry, size), bottom, size)


def _wrapped(canvas, geometry, text, y, *, size=None, font=BODY_FONT, center=False) -> float:
    size = size or geometry.scale.body_pt
    canvas.setFont(font, size)
    for line in simpleSplit(text, font, size, geometry.content.width):
        if y - size < geometry.content.y:
            raise ValueError("Story page text does not fit on the page")
        if center:
            canvas.drawCentredString(geometry.center_x, y, line)
        else:
            canvas.drawString(geometry.content.x, y, line)
        y -= size * LINE_GAP
    return y - size * 0.6


def fit_beat(text: str, width: float, scale: TypeScale = DEFAULT_SCALE) -> tuple[float, list[str]]:
    """The largest size in the scale's beat sizes at which the beat takes at most `beat_lines`.

    Raises rather than clip: a beat that needs a smaller size would be unreadable in print.
    """
    for size in scale.beat_sizes_pt:
        lines = simpleSplit(text, BODY_FONT, size, width)
        if len(lines) <= scale.beat_lines:
            return size, lines
    raise ValueError(
        f"A beat does not fit in {scale.beat_lines} lines at {scale.beat_sizes_pt[-1]:g} pt: "
        f"{text!r}"
    )


def beat_band_height(scale: TypeScale = DEFAULT_SCALE) -> float:
    """Room every puzzle page of a mystery with beats reserves, so its grids keep one size."""
    return BEAT_GAP_PT + scale.beat_lines * scale.beat_sizes_pt[0] * BEAT_LEADING


def draw_beat(
    canvas, text: str, left: float, top: float, width: float, scale: TypeScale = DEFAULT_SCALE
) -> None:
    """Draws the beat with its first line's top at `top`."""
    size, lines = fit_beat(text, width, scale)
    canvas.setFont(BODY_FONT, size)
    y = top - size
    for line in lines:
        canvas.drawString(left, y, line)
        y -= size * BEAT_LEADING


def beat_card_text_width(width: float) -> float:
    """The width a beat wraps at on a card `width` wide. The reply check uses it too."""
    return width - 2 * BEAT_CARD_PAD_PT


def beat_card_height(beats: list[str], width: float, scale: TypeScale) -> float:
    """Room for the longest of a mystery's beats, so its puzzle grids keep one size."""
    lines = max(len(fit_beat(beat, beat_card_text_width(width), scale)[1]) for beat in beats)
    return lines * scale.beat_sizes_pt[0] * BEAT_LEADING + BEAT_CARD_PAD_PT


def draw_beat_card(
    canvas, text: str, left: float, top: float, width: float, height: float, scale: TypeScale
) -> None:
    """The beat centred on a grey card of a given height (the large print page)."""
    size, lines = fit_beat(text, beat_card_text_width(width), scale)
    canvas.saveState()
    canvas.setFillGray(0.88)
    canvas.roundRect(left, top - height, width, height, 8, stroke=1, fill=1)
    canvas.restoreState()
    canvas.setFont(BODY_FONT, size)
    y = top - (height - len(lines) * size * BEAT_LEADING) / 2 - size
    for line in lines:
        canvas.drawCentredString(left + width / 2, y, line)
        y -= size * BEAT_LEADING


def draw_prologue(canvas, geometry: PageGeometry, story: StoryShape) -> list[Rect]:
    y = _heading(canvas, geometry, story.wording.prologue_heading)
    y = _wrapped(canvas, geometry, story.prologue, y)
    if story.detective:
        y = _wrapped(canvas, geometry, f"With {story.detective}", y, font=BOLD_FONT)
    return [_body_used(geometry, y)]


def _fitted(
    geometry: PageGeometry,
    art: VectorArt,
    body_bottom: float,
    max_width: float,
    max_height: float,
) -> Rect:
    """The art centred under the text, as large as the caps and the room left allow."""
    content = geometry.content
    top = body_bottom - PICTURE_GAP_PT
    scale = min(
        min(max_width, content.width) / art.width,
        min(max_height, max(top - content.y, 0)) / art.height,
    )
    width, height = art.width * scale, art.height * scale
    return Rect(geometry.center_x - width / 2, top - height, width, height)


def _draw_in(canvas, art: VectorArt, box: Rect) -> Rect:
    canvas.saveState()
    canvas.translate(box.x + box.width / 2, box.y + box.height / 2)
    art.draw(canvas, box.width, box.height)
    canvas.restoreState()
    return box


def _picture_below(canvas, geometry: PageGeometry, picture: VectorArt, body_bottom: float) -> Rect:
    box = _fitted(geometry, picture, body_bottom, PICTURE_MAX_PT, PICTURE_MAX_PT)
    if max(box.width, box.height) < PICTURE_MIN_PT:
        raise ValueError("The opening page does not have room for its picture")
    return _draw_in(canvas, picture, box)


def _scene_below(canvas, geometry: PageGeometry, scene: VectorArt, body_bottom: float) -> Rect:
    box = _fitted(geometry, scene, body_bottom, SCENE_MAX_WIDTH_PT, SCENE_MAX_HEIGHT_PT)
    # A hair of slack: a scene sized to exactly the minimum must not fail on rounding.
    if box.width < SCENE_MIN_WIDTH_PT - 0.01:
        raise ValueError(
            "The opening page does not have room for its scene: it would print "
            f"{box.width / 72:.2f} in wide, under {SCENE_MIN_WIDTH_PT / 72:g} in"
        )
    return _draw_in(canvas, scene, box)


def draw_opening(
    canvas,
    geometry: PageGeometry,
    mystery: StoryMystery,
    number: int,
    wording: StoryWording,
    picture: VectorArt | None = None,
    scene: VectorArt | None = None,
) -> list[Rect]:
    y = _heading(canvas, geometry, wording.opening_heading.format(number=number, port=mystery.port))
    y = _wrapped(canvas, geometry, mystery.opening, y)
    used = [_body_used(geometry, y)]
    if scene:
        used.append(_scene_below(canvas, geometry, scene, y))
    elif picture:
        used.append(_picture_below(canvas, geometry, picture, y))
    return used


def ending_lines(mystery: StoryMystery, wording: StoryWording) -> list[str]:
    """What the solution page says about the prologue: who the figure was, and which suspects the
    detail rules out. It comes from the stored traits, so it can never disagree with the scene."""
    prologue = mystery.prologue
    if prologue is None:
        return []
    fits = prologue.fits
    lines = [
        wording.ending_figure.format(
            figure=prologue.figure, detail=prologue.detail.replace("_", " "), fits=", ".join(fits)
        )
    ]
    ruled_out = [name for name in prologue.traits if name not in fits]
    if ruled_out:
        lines.append(
            wording.ending_ruled_out.format(
                detail=prologue.detail.replace("_", " "), names=", ".join(ruled_out)
            )
        )
    return lines


def draw_reveals(
    canvas, geometry: PageGeometry, story: StoryShape, mysteries: tuple[int, ...]
) -> list[Rect]:
    y = _heading(canvas, geometry, story.wording.reveals_heading)
    draw_band_stamp(canvas, geometry, "SOLVED")
    for index in mysteries:
        mystery = story.mysteries[index]
        y = _wrapped(
            canvas,
            geometry,
            f"Case {index + 1}: {mystery.port}",
            y,
            size=geometry.scale.subheading_pt,
            font=BOLD_FONT,
        )
        y = _wrapped(canvas, geometry, mystery.reveal, y)
        for line in ending_lines(mystery, story.wording):
            y = _wrapped(canvas, geometry, line, y)
    return [_body_used(geometry, y)]


PANEL_MIN_PT = 14  # a panel caption is read at a glance, so it is never smaller (the brief)
SILHOUETTE_HEIGHT_PT = 200
SILHOUETTE_FOOT_PT = 12


def draw_prologue_scene(
    canvas, geometry: PageGeometry, mystery: StoryMystery, number: int, wording: StoryWording
) -> list[Rect]:
    """The scene page: when and where, the printed scene, and the figure in the doorway."""
    prologue = mystery.prologue
    y = _heading(
        canvas, geometry, wording.prologue_scene_heading.format(number=number, port=mystery.port)
    )
    y = _wrapped(canvas, geometry, f"{prologue.time}, {prologue.place}", y, font=BOLD_FONT)
    if prologue.panels:
        size = max(PANEL_MIN_PT, geometry.scale.body_pt)
        for index, caption in enumerate(prologue.panels, start=1):
            y = _wrapped(canvas, geometry, f"{index}. {caption}", y, size=size)
    else:
        for paragraph in (prologue.text or "").split("\n"):
            y = _wrapped(canvas, geometry, paragraph, y)
    y = _wrapped(canvas, geometry, f"{prologue.planted} {prologue.two_meaning}", y)
    content = geometry.content
    foot = content.y + SILHOUETTE_FOOT_PT  # clear of the page number
    room = y - foot
    if room < SILHOUETTE_HEIGHT_PT * 0.6:
        raise ValueError("The prologue scene page does not have room for the silhouette")
    height = min(SILHOUETTE_HEIGHT_PT, room)
    width = height * 0.8
    box = Rect(geometry.center_x - width / 2, foot, width, height)
    draw_silhouette(canvas, box, (prologue.detail,))
    return [_body_used(geometry, content.y)]


def draw_prologue_notice(
    canvas, geometry: PageGeometry, mystery: StoryMystery, number: int, wording: StoryWording
) -> list[Rect]:
    """The notice page: three lines to write on, and a tick box for each suspect."""
    y = _heading(canvas, geometry, wording.notice_heading.format(number=number))
    y = _wrapped(canvas, geometry, wording.notice_things, y)
    left, right = geometry.content.x, geometry.content.x + geometry.content.width
    body = geometry.scale.body_pt
    for _ in range(3):
        y -= body * 1.8  # room to write by hand
        canvas.line(left, y, right, y)
    y -= body * 1.6
    y = _wrapped(canvas, geometry, wording.notice_suspects, y)
    box = body * 1.1
    for name in mystery.suspects:
        box_bottom = y - body * 0.2  # level with the name's baseline
        if box_bottom < geometry.content.y:
            raise ValueError("The notice page does not have room for every suspect")
        canvas.rect(left, box_bottom, box, box)
        canvas.setFont(BODY_FONT, body)
        canvas.drawString(left + box + 8, y, name)
        y -= box * 1.5
    y = _wrapped(canvas, geometry, wording.notice_keep, y - body, font=BOLD_FONT)
    return [_body_used(geometry, y)]


def draw_howto(
    canvas,
    geometry: PageGeometry,
    solutions_page: int,
    hints_page: int,
    wording: StoryWording = DEFAULT_WORDING,
) -> list[Rect]:
    """Draws the page and returns the rectangles its text and icon used."""
    y = _heading(canvas, geometry, wording.howto_heading)
    for line in wording.howto_lines:
        y = _wrapped(canvas, geometry, line, y)
    y = _wrapped(canvas, geometry, f"Hints start on page {hints_page}.", y)
    y = _wrapped(canvas, geometry, f"Solutions start on page {solutions_page}.", y)
    icon = _icon_below(canvas, geometry, draw_fingerprint, y, ICON_PT)
    return [_body_used(geometry, y), icon]


def draw_case_board(
    canvas,
    geometry: PageGeometry,
    mystery: StoryMystery,
    number: int,
    wording: StoryWording = DEFAULT_WORDING,
) -> list[Rect]:
    y = _heading(canvas, geometry, wording.board_heading.format(number=number, port=mystery.port))
    y = _wrapped(canvas, geometry, wording.board_intro, y)
    body = geometry.scale.body_pt
    tick = geometry.scale.label_pt + 1  # the side of the box beside a name
    base = [("Suspects", mystery.suspects), ("Places", mystery.places), ("Items", mystery.items)]
    columns = [base, mystery.extra_lists] if mystery.extra_lists else [base]
    width = geometry.content.width / len(columns)
    top, bottom = y, y
    for column, lists in enumerate(columns):
        left = geometry.content.x + column * width
        area = Rect(left, geometry.content.y, width, geometry.content.height)
        narrowed = replace(geometry, content=area)
        y = top
        for label, names in lists:
            size = geometry.scale.subheading_pt
            y = _wrapped(canvas, narrowed, label, y - 4, size=size, font=BOLD_FONT)
            for name in names:
                if y < geometry.content.y:
                    raise ValueError("The case board does not have room for every name")
                canvas.rect(left, y - 1, tick, tick)
                canvas.setFont(BODY_FONT, body)
                canvas.drawString(left + tick + 8, y, name)
                y -= body * 1.6
            y -= 6
        bottom = min(bottom, y)
    y = bottom
    stamp = _stamp_below(canvas, geometry, "CONFIDENTIAL", y)
    return [_body_used(geometry, y), stamp]


def _extra_answers(mystery: StoryMystery) -> list[str]:
    """The singular of each extra board heading: what the verdict page asks for as well."""
    return [heading.removesuffix("s") for heading, _ in mystery.extra_lists]


def _verdict_asks(mystery: StoryMystery) -> str:
    extra = [f"the {answer.lower()}" for answer in _extra_answers(mystery)]
    asks = ["the culprit", "the place", "the item", *extra]
    return f"{', '.join(asks[:-1])} and {asks[-1]}"


def draw_verdict(
    canvas,
    geometry: PageGeometry,
    mystery: StoryMystery,
    number: int,
    hints_page: int,
    wording: StoryWording = DEFAULT_WORDING,
) -> list[Rect]:
    y = _heading(canvas, geometry, wording.verdict_heading.format(number=number))
    draw_band_stamp(canvas, geometry, "OPEN CASE")
    y = _wrapped(
        canvas,
        geometry,
        f"Write {_verdict_asks(mystery)}. Stuck? The hints start on page {hints_page}.",
        y,
    )
    if mystery.prologue:
        y = _wrapped(canvas, geometry, wording.verdict_look_back, y, font=BOLD_FONT)
    left = geometry.content.x
    right = left + geometry.content.width
    body = geometry.scale.body_pt
    # The line starts after the widest label, which is wider in larger type.
    line_start = left + max(70, stringWidth("Puzzle 000", BODY_FONT, body) + 8)
    row_gap = max(LOG_LINE_PT, body * 1.6)
    for label in ("Culprit", "Place", "Item", *_extra_answers(mystery)):
        canvas.setFont(BOLD_FONT, body)
        canvas.drawString(left, y, label)
        canvas.line(line_start, y - 2, right, y - 2)
        y -= row_gap * 1.3
    y = _wrapped(
        canvas, geometry, "Clue log", y - 6, size=geometry.scale.subheading_pt, font=BOLD_FONT
    )
    for puzzle in range(mystery.first_puzzle, mystery.first_puzzle + mystery.puzzle_count):
        if y < geometry.content.y:
            raise ValueError("The verdict page does not have room for every clue line")
        canvas.setFont(BODY_FONT, body)
        canvas.drawString(left, y, f"Puzzle {puzzle + 1}")
        canvas.line(line_start, y - 2, right, y - 2)
        y -= row_gap
    return [_body_used(geometry, y)]


def draw_finale(canvas, geometry: PageGeometry, story: StoryShape) -> list[Rect]:
    y = _heading(canvas, geometry, story.wording.finale_heading)
    y = _wrapped(canvas, geometry, story.wording.finale_intro, y)
    y = _wrapped(canvas, geometry, f"The secret has {len(story.boxes)} letters.", y)
    label_pt = geometry.scale.label_pt
    box_pt = max(FINALE_BOX_PT, label_pt * 2.75)  # room for the number and a handwritten letter
    step = box_pt + FINALE_GAP_PT
    row_width = FINALE_COLUMNS * step - FINALE_GAP_PT
    left = geometry.center_x - row_width / 2
    lowest = y
    for box in range(len(story.boxes)):
        row, column = divmod(box, FINALE_COLUMNS)
        bottom = y - box_pt - row * step
        if bottom < geometry.content.y:
            raise ValueError("The final puzzle has more boxes than fit on one page")
        x = left + column * step
        canvas.rect(x, bottom, box_pt, box_pt)
        canvas.setFont(BODY_FONT, label_pt)
        canvas.drawString(x + 2, bottom + box_pt - label_pt - 1, str(box + 1))
        lowest = bottom
    icon = _icon_below(canvas, geometry, draw_fingerprint, lowest - FINALE_GAP_PT, ICON_PT)
    return [_body_used(geometry, lowest), icon]


def draw_hints(
    canvas, geometry: PageGeometry, story: StoryShape, mysteries: tuple[int, ...]
) -> list[Rect]:
    y = _heading(canvas, geometry, story.wording.hints_heading)
    draw_band_stamp(canvas, geometry, "EVIDENCE")
    for index in mysteries:
        mystery = story.mysteries[index]
        y = _wrapped(
            canvas,
            geometry,
            f"Case {index + 1}: {mystery.port}",
            y,
            size=geometry.scale.subheading_pt,
            font=BOLD_FONT,
        )
        for label, hint in zip(story.wording.hint_labels, mystery.hints, strict=True):
            y = _wrapped(canvas, geometry, f"{label}: {hint}", y, size=geometry.scale.hint_pt)
        y -= 6
    return [_body_used(geometry, y)]


def draw_confession(canvas, geometry: PageGeometry, story: StoryShape) -> list[Rect]:
    y = _heading(canvas, geometry, story.wording.confession_heading)
    draw_band_stamp(canvas, geometry, "CASE CLOSED")
    y = _wrapped(canvas, geometry, "The final puzzle spells:", y)
    y = _wrapped(
        canvas,
        geometry,
        story.phrase,
        y - 4,
        size=geometry.scale.subheading_pt,
        font=BOLD_FONT,
        center=True,
    )
    y = _wrapped(canvas, geometry, story.confession, y - 8)
    if story.epilogue:
        y = _wrapped(
            canvas,
            geometry,
            story.wording.epilogue_heading,
            y,
            size=geometry.scale.subheading_pt,
            font=BOLD_FONT,
        )
        y = _wrapped(canvas, geometry, story.epilogue, y)
    return [_body_used(geometry, y)]
