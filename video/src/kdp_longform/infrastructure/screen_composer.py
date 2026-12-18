"""Draws the full-width screens of a case file video: opening, board, hint, solution, outro.

A bar moves on every frame, so the picture never stands still (ADR 0008). Sentences and board
names are measured when the composer is built, so text that cannot fit fails before any frame.
"""

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from kdp_longform.domain.acting import card_state
from kdp_longform.domain.art_motion import mix_color, wave
from kdp_longform.domain.case_screen import (
    BOARD_SLOTS,
    CaseScreenPlan,
    CaseScreenState,
    screen_state_at,
)
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.item_card import LOCKED_NAME, card_sharpness, not_carried_by
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter, DrawnArt
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.cold_open_composer import load_pov_still
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.item_icons import ItemIcons
from kdp_longform.infrastructure.pillow_composer import _clock, make_backdrop
from kdp_longform.infrastructure.place_pin import place_pin
from kdp_longform.infrastructure.roadmap_icons import draw_icon
from kdp_longform.infrastructure.stage_text import (
    LABEL_HEIGHT,
    LABEL_SIZE,
    LINE_SPACING,
    MIN_TEXT_SIZE,
    StagePainter,
)

SLOT_LABELS = {"suspect": "Suspects", "place": "Places", "item": "Items"}
NAME_SIZE = 36
NAMES_HEIGHT = 330  # the board lists. The clue sentences take the rest of the body
CLUE_SIZE = 30
GUTTER = 32
NO_SHIFT = (0, 0)
PROMO_KINDS = ("book", "end")  # the book mention and the end screen
SCENE_KINDS = ("opening", "outro")  # these draw the scene behind a scrim
SLOT_RADIUS = 20
# A themed case (ADR 0016) makes room for portraits and pictures.
THEMED_NAMES_HEIGHT = 372
THEMED_ROW = 62.0
THEMED_SUSPECT_BAND = 240
THEMED_PICTURE_Y = 150
THEMED_ANSWER_Y = 330
THEMED_REVEAL_Y = 470
ANSWER_PICTURE = 170
CULPRIT_WIDTH = 400  # the column of the culprit on the closing screen
CULPRIT_NAME_HEIGHT = 64
CARD_NAME_SIZE = 22
CARD_NOTE_SIZE = 16
CARD_PAD = 6
COLD_CARD_MIN_H = 140  # below this the cold open card is too small to read, so it is left out
COLD_CARD_FRAME = 4
_COLD_CARDS: dict[tuple, Image.Image] = {}  # the cold open card of the case being drawn
OPTION_SIZE = 64  # the word on an odd one out card, shrunk to fit its card
OPTION_LETTER_SIZE = 120
OPTION_TEXT_X = 160  # where the word starts inside its card
OPTION_CLOCK_HEIGHT = 110
SUSPECT_SIZE = 40  # a suspect's name on its card, shrunk to fit
SUSPECT_BAND = 150  # the opening keeps this much of the body, at the bottom, for the cards


@dataclass(frozen=True)
class BoardName:
    slot: str
    name: str
    box: Rect
    font: ImageFont.FreeTypeFont
    # Item cards only (ADR 0010): the card, its icon and the font of its note.
    card: Rect | None = None
    icon: Rect | None = None
    tag: str = ""
    item_index: int = -1
    note_font: ImageFont.FreeTypeFont | None = None
    face: Rect | None = None  # a themed board shows the suspect's portrait here


def note_text(suspects: tuple[str, ...]) -> str:
    return "Not carried by " + ", ".join(suspects)


class ScreenComposer(StagePainter):
    def __init__(
        self,
        plan: CaseScreenPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: ScreenLayout,
        art: ArtPainter | None = None,
        scenery: CaseScenery | None = None,
        pov_still: Path | None = None,
    ) -> None:
        super().__init__(book_title_badge, settings, theme, fonts, layout, art)
        self.plan = plan
        self.scenery = scenery
        self.pov_still = pov_still  # the beat-7 still a board with a POV cold open pins (ADR 0023)
        self._names_height = THEMED_NAMES_HEIGHT if scenery else NAMES_HEIGHT
        self._band = THEMED_SUSPECT_BAND if scenery else SUSPECT_BAND
        if plan.kind in PROMO_KINDS and not (art and art.has_cover and layout.cover):
            raise PlanError(f"the {plan.kind} screen needs a cleared cover")
        # The hook art shows through a dark scrim, so the text on it stays readable.
        self._hook_art = bool(
            scenery is None and art and art.has_scene and plan.kind in SCENE_KINDS
        )
        figures = scenery.look.body_states if scenery else {}
        self._culprit = plan.culprit if plan.kind == "outro" and plan.culprit in figures else ""
        # Item cards need art to be on, so a render with no art keeps the plain name list.
        self._cards = bool(art and plan.kind == "board" and plan.item_tags)
        self._icons = ItemIcons()
        scrim = round(255 * settings.art.hook_scrim)
        self._scrim = Image.new("L", (settings.stage.width, settings.stage.height), scrim)
        self._blocks = {}  # name -> (box, font role, TextBlock)
        self._wrap_all()
        self._names = self._place_names() if plan.kind == "board" else ()
        self.cold_card = self._cold_card_box()
        self._background = self._draw_background()
        if self.cold_card is not None:
            self._paint_cold_card(self._background, self.cold_card, book_title_badge)
        self._last: tuple[tuple, Image.Image] | None = None

    def _add_block(self, name: str, text: str, role: str, size: int, box: Rect) -> None:
        self._blocks[name] = (box, role, self._wrap(text, role, size, box, label_height=0))

    def _wrap_all(self) -> None:
        plan, body = self.plan, self.layout.body
        if plan.kind == "opening":
            self._add_block("lead", plan.lead, "heading", 56, Rect(body.x, body.y, body.w, 160))
            # Suspect cards sit in a band at the bottom, so the text keeps clear of them.
            band = self._band if plan.names else 0
            below = Rect(body.x, body.y + 192, body.w, body.h - 192 - band)
            self._add_block("text", plan.text, "body", 48, below)
            self._check_suspects()
        elif plan.kind == "hint":
            self._add_block("text", plan.text, "body", 60, Rect(body.x, body.y + 40, body.w, 330))
        elif plan.kind == "solution":
            self._add_block("lead", plan.lead, "heading", 52, Rect(body.x, body.y, body.w, 140))
            top = THEMED_REVEAL_Y if self.scenery else 330
            below = Rect(body.x, body.y + top, body.w, body.h - top)
            self._add_block("text", plan.text, "body", 38, below)
        elif plan.kind == "outro":
            width = body.w - (CULPRIT_WIDTH + GUTTER if self._culprit else 0)
            middle = Rect(body.x, body.y + 140, width, 360)
            self._add_block("lead", plan.lead, "heading", 64, middle)
            if plan.text:  # the real counts of the book, under the closing line
                self._add_block(
                    "text", plan.text, "body", 40, Rect(body.x, body.y + 520, width, 80)
                )
        elif plan.kind in PROMO_KINDS:
            self._wrap_promo()
        elif plan.kind == "odd_one_out":
            self._check_options()
        elif plan.kind in ("ranks", "roadmap"):
            pass  # one short line each, fitted as it is drawn
        else:
            self._add_clue_blocks()

    def option_box(self, index: int) -> Rect:
        """Card `index` of the odd one out: two columns, two rows, with the clock row below."""
        body = self.layout.body
        width = (body.w - GUTTER) / 2
        height = (body.h - OPTION_CLOCK_HEIGHT - GUTTER) / 2
        row, column = divmod(index, 2)
        return Rect(
            body.x + column * (width + GUTTER), body.y + row * (height + GUTTER), width, height
        )

    def suspect_box(self, index: int) -> Rect:
        """Card `index` of the opening: one row of cards along the bottom of the body."""
        body, count = self.layout.body, len(self.plan.names[0])
        width = (body.w - (count - 1) * GUTTER) / count
        return Rect(
            body.x + index * (width + GUTTER),
            body.bottom - self._band + GUTTER,
            width,
            self._band - GUTTER,
        )

    def _check_suspects(self) -> None:
        """Each name must fit its card, so text that is too long fails before any frame."""
        for index, name in enumerate(self.plan.names[0] if self.plan.names else ()):
            box = self.suspect_box(index)
            fitted = self._fit(name, "heading", SUSPECT_SIZE, box.w - 24)
            if fitted.getlength(name) > box.w - 24 or fitted.size < MIN_TEXT_SIZE:
                raise PlanError(f"this suspect name does not fit its card: {name[:60]!r}")

    def _draw_suspects(self, draw: ImageDraw.ImageDraw, state: CaseScreenState) -> None:
        for index, name in enumerate(self.plan.names[0]):
            if state.appeared[index] <= 0:
                continue
            box = self.suspect_box(index)
            draw.rounded_rectangle(
                (box.x, box.y, box.right, box.bottom),
                radius=SLOT_RADIUS,
                fill=self.color("panel"),
                outline=self.color("accent"),
                width=2,
            )
            if self.scenery is None:
                label = Rect(box.x + 12, box.y + 8, box.w - 24, LABEL_HEIGHT)
                self._draw_line(draw, NO_SHIFT, "suspect", "Suspect", "body", 22, label, "text_dim")
                name_box = Rect(box.x + 12, box.y + 36, box.w - 24, box.h - 40)
            else:  # the portrait takes the top of the card, with the name centred under it
                font = self._fit(name, "heading", SUSPECT_SIZE, box.w - 24)
                room = Rect(box.x + 12, box.bottom - 58, box.w - 24, 54)
                at = (box.x + (box.w - font.getlength(name)) / 2, room.y)
                self.drawn_text.append(
                    self._record("suspect", draw, at, name, font, room, fill=self.color("text"))
                )
                continue
            self._draw_line(
                draw, NO_SHIFT, "suspect", name, "heading", SUSPECT_SIZE, name_box, "text"
            )

    def _check_options(self) -> None:
        """Each word must fit its card at the size that every card shares, before any frame."""
        for index, word in enumerate(self.plan.options):
            box = self.option_box(index)
            fitted = self._fit(word, "heading", OPTION_SIZE, box.w - OPTION_TEXT_X - 24)
            if fitted.getlength(word) > box.w - OPTION_TEXT_X - 24 or fitted.size < MIN_TEXT_SIZE:
                raise PlanError(f"this word does not fit its card: {word[:60]!r}")

    def _wrap_promo(self) -> None:
        """The book mention and the end screen: the cover at the left, text beside it."""
        plan, body, cover = self.plan, self.layout.body, self.layout.cover
        left = cover.right + 64
        right = self.layout.slots[0].x - 48 if plan.kind == "end" else body.right
        width = right - left
        self._add_block("lead", plan.lead, "heading", 64, Rect(left, body.y + 40, width, 240))
        if plan.text:
            self._add_block("text", plan.text, "body", 40, Rect(left, body.y + 300, width, 120))
        # The Amazon line is the badge text the domain rules fix, in a larger size.
        self._add_block("amazon", self.badge_text, "body", 44, Rect(left, body.y + 450, width, 140))

    def _add_clue_blocks(self) -> None:
        """All sentences of one board share the size that the longest of them needs."""
        sentences = [f"{i + 1}. {clue.sentence}" for i, clue in enumerate(self.plan.clues)]
        size = CLUE_SIZE
        for i, sentence in enumerate(sentences):
            size = min(size, self._wrap(sentence, "body", size, self.clue_box(i), 0).size)
        for i, sentence in enumerate(sentences):
            self._add_block(f"clue{i}", sentence, "body", size, self.clue_box(i))

    def clue_box(self, index: int) -> Rect:
        """Two columns, filled downwards. The row count comes from the whole mystery."""
        body = self.layout.body
        rows = math.ceil(max(1, self.plan.board_rows) / 2)
        height = min(100.0, (body.h - self._names_height) / rows)
        column, row = divmod(index, rows)
        width = (body.w - GUTTER) / 2
        x = body.x + column * (width + GUTTER)
        return Rect(x, body.y + self._names_height + row * height, width, height)

    def _cold_card_box(self) -> Rect | None:
        """Where a board pins the POV cold open's beat-7 still (ADR 0023): right of the place names,
        so it stays in one spot on every board. When the names leave too little room there, it
        goes under the clues of the right column. None with no cold open."""
        if self.plan.kind != "board" or self.plan.pov_cold_open is None or self.scenery is None:
            return None
        body = self.layout.body
        column_w = (body.w - 2 * GUTTER) / 3
        places = [entry for entry in self._names if entry.slot == "place"]
        left = max((entry.box.x + entry.font.getlength(entry.name) for entry in places), default=0)
        beside = self._card_in(
            left + GUTTER,
            body.y + LABEL_HEIGHT,
            body.x + 2 * column_w + GUTTER,
            body.y + self._names_height,
        )
        if beside is not None:
            return beside
        rows = math.ceil(max(1, self.plan.board_rows) / 2)
        column_top = self.clue_box(rows)  # the first row of the right column
        top = column_top.y + max(0, len(self.plan.clues) - rows) * column_top.h
        under = self._card_in(column_top.x, top, body.right, body.bottom)
        if under is None:  # the round list promises the card to `release`, so fail loudly
            raise PlanError("this case board has no room for the cold open card")
        return under

    @staticmethod
    def _card_in(left: float, top: float, right: float, bottom: float) -> Rect | None:
        """The largest 16:9 card, right-aligned in the space with room for its frame."""
        room_w = right - left - 2 * COLD_CARD_FRAME
        height = min(bottom - top - 2 * COLD_CARD_FRAME, room_w * 9 / 16)
        if height < COLD_CARD_MIN_H:
            return None
        width = height * 16 / 9
        return Rect(right - width - COLD_CARD_FRAME, top + COLD_CARD_FRAME, width, height)

    def _paint_cold_card(self, image: Image.Image, box: Rect, badge: str) -> None:
        size = (round(box.w), round(box.h))
        # Every board pins the same beat-7 still, so it is loaded once per worker and plan.
        key = (str(self.pov_still), badge, size)
        if key not in _COLD_CARDS:
            still = load_pov_still(self.pov_still)
            _COLD_CARDS.clear()  # one case per render, so one entry is enough
            _COLD_CARDS[key] = still.convert("RGB").resize(size, Image.Resampling.LANCZOS)
        card = _COLD_CARDS[key]
        image.paste(card, (round(box.x), round(box.y)))
        ImageDraw.Draw(image).rectangle(
            (
                box.x - COLD_CARD_FRAME,
                box.y - COLD_CARD_FRAME,
                box.right + COLD_CARD_FRAME,
                box.bottom + COLD_CARD_FRAME,
            ),
            outline=self.color("accent"),
            width=COLD_CARD_FRAME,
        )

    def _draw_background(self) -> Image.Image:
        stage = self.settings.stage
        if self.scenery is None:
            image = make_backdrop(
                stage.width,
                stage.height,
                self.color("background_top"),
                self.color("background_bottom"),
            )
        else:
            story = self.plan.kind == "opening"
            image = self.scenery.dark_backdrop((stage.width, stage.height), story).copy()
            head, badge = self.layout.header, self.layout.badge
            width = stage.width - 2 * (head.x - 24)
            box = Rect(head.x - 24, head.y - 16, width, badge.bottom - head.y + 28)
            self.scenery.panel(image, box, self.color("panel"))
            if story:
                self._paint_story_panel(image)
        draw = ImageDraw.Draw(image)
        for slot in self.layout.slots if self.plan.kind == "end" else ():
            draw.rounded_rectangle(
                (slot.x, slot.y, slot.right, slot.bottom),
                radius=SLOT_RADIUS,
                fill=self.color("panel"),
            )
        header, sub = self.layout.header, self.layout.subheader
        self._draw_line(draw, NO_SHIFT, "header", self.plan.title, "heading", 60, header, "accent")
        self._draw_line(
            draw, NO_SHIFT, "subheader", self.plan.subtitle, "body", 30, sub, "text_dim"
        )
        if self.plan.aside:
            width = header.w * 0.6
            box = Rect(header.right - width, header.y + 14, width, header.h)
            self._draw_line(
                draw, NO_SHIFT, "aside", self.plan.aside, "heading", 36, box, "accent", right=True
            )
        self._draw_badge(draw)
        return image

    def _paint_story_panel(self, image: Image.Image) -> None:
        """A panel as tall as the story text only, so the scene shows below and around it."""
        lead_box = self._blocks["lead"][0]
        text_box, _role, text = self._blocks["text"]
        bottom = min(text_box.bottom, text_box.y + len(text.lines) * text.size * LINE_SPACING)
        box = Rect(lead_box.x - 24, lead_box.y - 8, lead_box.w + 48, bottom - lead_box.y + 24)
        self.scenery.panel(image, box, self.color("panel"))

    def frame(self, t: float, moving: bool = True) -> Image.Image:
        """With `moving` False, the frame holds only what a story page cuts into layers
        (ADR 0028): no bar and no idle motion, which the page draws itself."""
        state = screen_state_at(self.plan, t)
        idle = t if moving else 0.0
        hint = self.plan.kind == "hint"
        odd = self.plan.kind == "odd_one_out"
        seconds = math.ceil(state.remaining_s) if hint else 0
        revealed = odd and t >= self.plan.answer_at_s
        if odd:
            seconds = 0 if revealed else math.ceil(self.plan.answer_at_s - t)
        # Text changes only when something becomes visible. Growing lines are drawn per frame.
        sharp = self.card_sharpness_at(t)
        # A card's name shows once it is no longer locked, so that change is part of the key.
        key = (
            seconds,
            tuple(shown > 0 for shown in state.appeared),
            tuple(value > 0 for value in sharp),
            revealed,
        )
        if self._last is None or self._last[0] != key:
            content = self._background.copy()
            self._draw_content(ImageDraw.Draw(content), state, seconds, sharp, revealed)
            self._last = (key, content)
        image = self._last[1].copy()
        if self._hook_art:
            image = self.art.hook_frame(idle, self.plan.duration_s, self.plan.kind == "outro")
            image.paste(self._last[1], (0, 0), self._scrim)
        draw = ImageDraw.Draw(image)
        if self.plan.kind == "board":
            self._draw_cross_outs(draw, state)
        if self.art is not None:
            self.art.drawn.clear()
        if self._cards:
            self._paint_icons(image, state, sharp)
        if self.scenery is not None:
            self._paint_faces(image, state, idle)
        if self.plan.kind in PROMO_KINDS:
            self.art.paint_cover(image, self.layout.cover, idle)
        if self.plan.kind == "end":
            self._draw_slot_frames(draw, idle)
        if not moving:
            return image
        low = hint and state.remaining_s <= self.settings.timer.low_time_s
        # No minimum width: a bar that stops shrinking near the end would freeze the picture.
        self._draw_bar(
            draw,
            0,
            state.remaining_s / self.plan.duration_s,
            "bar_low" if low else "bar_fill",
            min_width=0,
        )
        self.paint_badge_cover(image, t)
        return image

    def _draw_slot_frames(self, draw: ImageDraw.ImageDraw, t: float) -> None:
        """The two empty slots for YouTube's end screen elements. Their frames pulse."""
        period = self.settings.art.cover_tilt_period_s
        share = 0.5 + 0.5 * wave(t, 1.0, period)
        accent, back = self.color("accent"), self.color("panel")
        color = mix_color(back, accent, 0.35 + 0.65 * share)
        for slot in self.layout.slots:
            draw.rounded_rectangle(
                (slot.x, slot.y, slot.right, slot.bottom),
                radius=SLOT_RADIUS,
                outline=color,
                width=4,
            )

    def _draw_text_block(self, draw: ImageDraw.ImageDraw, name: str, color: str = "text") -> None:
        box, role, block = self._blocks[name]
        self._draw_wrapped(draw, NO_SHIFT, name, box, role, block, block.lines, color=color)

    def _draw_content(
        self,
        draw: ImageDraw.ImageDraw,
        state: CaseScreenState,
        seconds: int,
        sharp=(),
        revealed: bool = False,
    ):
        kind = self.plan.kind
        if kind == "odd_one_out":
            self._draw_options(draw, state, seconds, revealed)
        elif kind == "roadmap":
            self._draw_roadmap(draw, state)
        elif kind == "ranks":
            self._draw_ranks(draw, state)
        elif kind == "board":
            self._draw_board(draw, state, sharp)
        elif kind == "solution":
            self._draw_solution(draw, state)
        elif kind == "hint":
            self._draw_text_block(draw, "text")
            self._draw_countdown(draw, seconds)
        elif kind == "outro":
            self._draw_text_block(draw, "lead")
            if "text" in self._blocks:
                self._draw_text_block(draw, "text", "text_dim")
            if self._culprit:
                self._draw_culprit_name(draw)
        elif kind in PROMO_KINDS:
            self._draw_text_block(draw, "lead", "accent")
            if "text" in self._blocks:
                self._draw_text_block(draw, "text")
            self._draw_text_block(draw, "amazon")
        else:
            self._draw_text_block(draw, "lead", "accent")
            self._draw_text_block(draw, "text")
            if self.plan.names:
                self._draw_suspects(draw, state)

    def _draw_ranks(self, draw: ImageDraw.ImageDraw, state: CaseScreenState) -> None:
        body = self.layout.body
        height = min(120.0, body.h / len(self.plan.options))
        for index, line in enumerate(self.plan.options):
            if state.appeared[index] <= 0:
                continue
            box = Rect(body.x, body.y + 40 + index * height, body.w, height)
            self._draw_line(draw, NO_SHIFT, "rank", line, "heading", 64, box, "text")

    def _draw_roadmap(self, draw: ImageDraw.ImageDraw, state: CaseScreenState) -> None:
        """One card per part of the video, left to right, as the detective names them."""
        body, count = self.layout.body, len(self.plan.options)
        width = (body.w - (count - 1) * GUTTER) / count
        for index, (icon, label) in enumerate(zip(self.plan.icons, self.plan.options, strict=True)):
            if state.appeared[index] <= 0:
                continue
            box = Rect(body.x + index * (width + GUTTER), body.y + 130, width, 360)
            draw.rounded_rectangle(
                (box.x, box.y, box.right, box.bottom),
                radius=SLOT_RADIUS,
                fill=self.color("panel"),
            )
            size = min(150.0, width * 0.6)
            place = Rect(box.x + (width - size) / 2, box.y + 60, size, size)
            draw_icon(draw, icon, place, self.color("accent"))
            font = self._fit(label, "heading", 40, width - 32)
            text_width = font.getlength(label)
            name = Rect(box.x + (width - text_width) / 2, box.y + 260, text_width, 60)
            self._draw_line(draw, NO_SHIFT, "roadmap", label, "heading", 40, name, "text")

    def _draw_options(
        self, draw: ImageDraw.ImageDraw, state: CaseScreenState, seconds: int, revealed: bool
    ) -> None:
        """Four lettered cards. The odd one stays lit after the answer and the others dim."""
        plan = self.plan
        for index, word in enumerate(plan.options):
            if state.appeared[index] <= 0:
                continue
            box = self.option_box(index)
            odd = index == plan.odd_index
            fill = self.color("panel")
            outline = self.color("accent" if (revealed and odd) else "text_dim")
            draw.rounded_rectangle(
                (box.x, box.y, box.right, box.bottom),
                radius=SLOT_RADIUS,
                fill=fill,
                outline=outline,
                width=6 if (revealed and odd) else 2,
            )
            dim = revealed and not odd
            color = "text_dim" if dim else "text"
            letter_box = Rect(box.x + 24, box.y, OPTION_TEXT_X - 24, box.h)
            letter = "ABCD"[index]
            self._draw_line(
                draw,
                NO_SHIFT,
                "option",
                letter,
                "heading",
                OPTION_LETTER_SIZE,
                Rect(letter_box.x, box.y + box.h * 0.2, letter_box.w, box.h * 0.7),
                "accent",
            )
            word_box = Rect(
                box.x + OPTION_TEXT_X, box.y + box.h * 0.3, box.w - OPTION_TEXT_X - 24, box.h * 0.5
            )
            self._draw_line(draw, NO_SHIFT, "option", word, "heading", OPTION_SIZE, word_box, color)
        body = self.layout.body
        clock_box = Rect(
            body.x, body.bottom - OPTION_CLOCK_HEIGHT + 20, body.w, OPTION_CLOCK_HEIGHT - 20
        )
        if revealed:
            text = f"Odd one out: {'ABCD'[plan.odd_index]}"
            self._draw_line(draw, NO_SHIFT, "countdown", text, "heading", 72, clock_box, "accent")
        elif state.appeared and all(shown >= 1 for shown in state.appeared):
            self._draw_line(
                draw,
                NO_SHIFT,
                "countdown",
                f"Think: {_clock(seconds)}",
                "heading",
                72,
                clock_box,
                "text",
            )

    def _draw_countdown(self, draw: ImageDraw.ImageDraw, seconds: int) -> None:
        body = self.layout.body
        box = Rect(body.x, body.bottom - 130, body.w, 110)
        color = "bar_low" if seconds <= self.settings.timer.low_time_s else "text"
        label = f"Think: {_clock(seconds)}"
        self._draw_line(draw, NO_SHIFT, "countdown", label, "heading", 80, box, color)

    def _draw_solution(self, draw: ImageDraw.ImageDraw, state: CaseScreenState) -> None:
        self._draw_text_block(draw, "lead", "accent")
        body = self.layout.body
        width = (body.w - 2 * GUTTER) / 3
        top = body.y + (160 if self.scenery is None else THEMED_ANSWER_Y)
        for i, (label, name) in enumerate(self.plan.answer):
            if state.appeared[i] <= 0:
                continue
            x = body.x + i * (width + GUTTER)
            label_box = Rect(x, top, width, LABEL_HEIGHT)
            self._draw_line(
                draw, NO_SHIFT, "answer", label, "body", LABEL_SIZE, label_box, "text_dim"
            )
            name_box = Rect(x, top + LABEL_HEIGHT, width, 100)
            self._draw_line(draw, NO_SHIFT, "answer", name, "heading", 56, name_box, "text")
        if state.appeared[-1] > 0:
            self._draw_text_block(draw, "text")

    def _paint_faces(self, image: Image.Image, state: CaseScreenState, t: float) -> None:
        """The portraits and the pictures of a themed case. Every portrait has one size, and the
        suspects breathe and blink. A suspect the board has crossed out looks relieved."""
        kind = self.plan.kind
        if kind == "opening" and self.plan.names:
            for index, name in enumerate(self.plan.names[0]):
                if state.appeared[index] > 0:
                    box = self.suspect_box(index)
                    side = round(box.h - 72)
                    x = box.x + (box.w - side) / 2
                    self._paste_face(image, name, side, x, box.y + 12, self._moving(t, index))
        elif kind == "board":
            struck = self.crossed_names(state)
            place = 0  # among the suspects
            for index, entry in enumerate(self._names):
                if entry.face is None:
                    continue
                if self._shown(index, state):
                    face = entry.face
                    relieved = (entry.slot, entry.name) in struck
                    card = self._moving(t, place, relieved)
                    self._paste_face(image, entry.name, round(face.w), face.x, face.y, card)
                place += 1
        elif kind == "solution":
            self._paint_answer(image, state, t)
        elif self._culprit:
            self._paint_culprit(image, t)

    def culprit_box(self) -> Rect:
        """Where the culprit stands: the right of the body, with the name under the feet."""
        body = self.layout.body
        height = body.h - CULPRIT_NAME_HEIGHT
        return Rect(body.right - CULPRIT_WIDTH, body.y, CULPRIT_WIDTH, height)

    def _draw_culprit_name(self, draw: ImageDraw.ImageDraw) -> None:
        box = self.culprit_box()
        name = self._culprit
        font = self._fit(name, "heading", SUSPECT_SIZE, box.w)
        if font.getlength(name) > box.w or font.size < MIN_TEXT_SIZE:
            raise PlanError(f"this suspect name does not fit under the figure: {name[:60]!r}")
        room = Rect(box.x, box.bottom + 8, box.w, CULPRIT_NAME_HEIGHT - 8)
        at = (box.x + (box.w - font.getlength(name)) / 2, room.y)
        self.drawn_text.append(
            self._record("culprit", draw, at, name, font, room, fill=self.color("text"))
        )

    def _paint_culprit(self, image: Image.Image, t: float) -> None:
        box = self.culprit_box()
        picture = self.scenery.suspect_figure(
            self._culprit, round(box.w), round(box.h), self._moving(t, 0)
        )
        at = (round(box.x + (box.w - picture.width) / 2), round(box.bottom - picture.height))
        image.paste(picture, at, picture)

    def _moving(self, t: float, place: int, relieved: bool = False) -> str:
        stagger = self.settings.case_look.card_stagger_s
        return card_state(t, place, stagger, relieved, self.settings.character)

    def _paste_face(
        self, image: Image.Image, name: str, side: int, x: float, y: float, state: str
    ) -> None:
        face = self.scenery.portrait(name, side, state)
        image.paste(face, (round(x), round(y)), face)

    def _paint_answer(self, image: Image.Image, state: CaseScreenState, t: float) -> None:
        """The culprit's portrait, a pin for the place and the item's icon."""
        body = self.layout.body
        width = (body.w - 2 * GUTTER) / 3
        top = round(body.y + THEMED_PICTURE_Y)
        accent = self.color("accent")
        for i, (_label, name) in enumerate(self.plan.answer):
            if state.appeared[i] <= 0:
                continue
            x = round(body.x + i * (width + GUTTER))
            if i == 0:
                self._paste_face(image, name, ANSWER_PICTURE, x, top, self._moving(t, 0))
            elif i == 1:
                image.paste(accent, (x, top), place_pin(ANSWER_PICTURE))
            else:
                tag = self.plan.item_tags[0] if self.plan.item_tags else "plain"
                image.paste(accent, (x, top), self._icons.mask(tag, ANSWER_PICTURE))

    def crossed_names(self, state: CaseScreenState) -> dict[tuple[str, str], float]:
        """(slot, name) -> how much of its strike line shows."""
        struck: dict[tuple[str, str], float] = {}
        for i, clue in enumerate(self.plan.clues):
            if clue.crossed is None:
                continue
            new = i - self.plan.first_new_clue
            shown = 1.0 if new < 0 else state.appeared[new]
            if shown > 0:
                struck[clue.crossed] = max(shown, struck.get(clue.crossed, 0.0))
        return struck

    def _place_names(self) -> tuple[BoardName, ...]:
        body, columns = self.layout.body, self.plan.names
        width = (body.w - 2 * GUTTER) / 3
        longest = max(len(names) for names in columns)
        tallest = THEMED_ROW if self.scenery else 52.0
        row_height = min(tallest, (self._names_height - LABEL_HEIGHT - 16) / max(1, longest))
        placed = []
        if self._cards and len(self.plan.item_tags) != len(columns[2]):
            raise PlanError("the item tags and the item names differ in number")
        for column, (slot, names) in enumerate(zip(BOARD_SLOTS, columns, strict=True)):
            x = body.x + column * (width + GUTTER)
            for row, name in enumerate(names):
                box = Rect(x, body.y + LABEL_HEIGHT + row * row_height, width, row_height)
                if self._cards and slot == "item":
                    placed.append(self._place_card(name, row, box))
                    continue
                face = None
                if self.scenery is not None and slot == "suspect":
                    face = Rect(box.x, box.y, row_height - 2, row_height - 2)
                    box = Rect(face.right + 12, box.y + 6, width - row_height - 10, row_height - 6)
                elif self.scenery is not None:  # level with the names beside the portraits
                    box = Rect(box.x, box.y + 6, width, row_height - 6)
                room = box.w - 8
                font = self._fit(name, "body", min(NAME_SIZE, int(row_height * 0.78)), room)
                if font.getlength(name) > room or font.size > row_height:
                    raise PlanError(f"this board name does not fit on screen: {name[:60]!r}")
                placed.append(BoardName(slot, name, box, font, face=face))
        return tuple(placed)

    def _place_card(self, name: str, item_index: int, row: Rect) -> BoardName:
        """One item card: the icon at the left, the name, and room for a note under the name.
        Name and note are measured now, for the longest note the board can show."""
        card = Rect(row.x, row.y + 2, row.w, row.h - 4)
        side = round(card.h - 2 * CARD_PAD)
        icon = Rect(card.x + CARD_PAD + 2, card.y + CARD_PAD, side, side)
        text_x = icon.right + 12
        box = Rect(text_x, card.y + 2, card.right - text_x - CARD_PAD, card.h)
        font = self._fit(name, "body", CARD_NAME_SIZE, box.w - 8)
        if font.getlength(name) > box.w - 8:
            raise PlanError(f"this item name does not fit on its card: {name[:60]!r}")
        note_font = None
        suspects = not_carried_by(self.plan.clues, self.plan.first_new_clue, None, name)
        if suspects:
            text = note_text(suspects)
            note_font = self._fit(text, "body", CARD_NOTE_SIZE, box.w - 8)
            if note_font.getlength(text) > box.w - 8:
                raise PlanError(f"this card note does not fit: {text[:60]!r}")
        else:  # no note can appear on this board, so the name sits in the middle
            box = Rect(box.x, card.y + (card.h - font.size * 1.25) / 2, box.w, box.h)
        return BoardName(
            "item",
            name,
            box,
            font,
            card,
            icon,
            self.plan.item_tags[item_index],
            item_index,
            note_font,
        )

    def _draw_board(
        self, draw: ImageDraw.ImageDraw, state: CaseScreenState, sharp: tuple[float, ...]
    ) -> None:
        body, plan = self.layout.body, self.plan
        struck = self.crossed_names(state)
        width = (body.w - 2 * GUTTER) / 3
        for column, slot in enumerate(BOARD_SLOTS):
            label_box = Rect(body.x + column * (width + GUTTER), body.y, width, LABEL_HEIGHT)
            self._draw_line(
                draw, NO_SHIFT, "label", SLOT_LABELS[slot], "body", LABEL_SIZE, label_box, "accent"
            )
        for index, entry in enumerate(self._names):
            if self._shown(index, state):
                if entry.card is not None:
                    self._draw_card_text(draw, state, entry, struck, sharp[entry.item_index])
                    continue
                color = self.color("text_dim" if (entry.slot, entry.name) in struck else "text")
                at = (entry.box.x, entry.box.y)
                self.drawn_text.append(
                    self._record("name", draw, at, entry.name, entry.font, entry.box, fill=color)
                )
        for i in range(len(plan.clues)):
            new = i - plan.first_new_clue
            if new >= 0 and state.appeared[new] <= 0:
                continue
            latest = i in plan.lit_clues if plan.lit_clues else plan.highlight_new and new >= 0
            self._draw_text_block(draw, f"clue{i}", "accent" if latest else "text")

    def _shown(self, index: int, state: CaseScreenState) -> bool:
        """On the first board, which has no clue yet, the names appear one by one."""
        return bool(self.plan.clues) or state.appeared[index] > 0

    def _draw_card_text(
        self,
        draw: ImageDraw.ImageDraw,
        state: CaseScreenState,
        entry: BoardName,
        struck: dict[tuple[str, str], float],
        sharpness: float,
    ) -> None:
        """The card's panel, its name and its note. The icon moves, so `_paint_icons` has it."""
        card, box = entry.card, entry.box
        draw.rounded_rectangle(
            (card.x, card.y, card.right, card.bottom), radius=10, fill=self.color("panel")
        )
        locked = sharpness <= 0
        name = LOCKED_NAME if locked else entry.name
        dim = locked or (entry.slot, entry.name) in struck
        color = self.color("text_dim" if dim else "text")
        self.drawn_text.append(
            self._record("name", draw, (box.x, box.y), name, entry.font, box, fill=color)
        )
        suspects = not_carried_by(
            self.plan.clues, self.plan.first_new_clue, state.appeared, entry.name
        )
        if locked or not suspects or entry.note_font is None:
            return
        at = (box.x, box.y + entry.font.size + 1)
        allowed = Rect(box.x, card.y, box.w, card.h)
        self.drawn_text.append(
            self._record(
                "note",
                draw,
                at,
                note_text(suspects),
                entry.note_font,
                allowed,
                fill=self.color("text_dim"),
            )
        )

    def _paint_icons(
        self, image: Image.Image, state: CaseScreenState, sharp: tuple[float, ...]
    ) -> None:
        """The card icons, drawn on every frame because a locked one sharpens."""
        struck = self.crossed_names(state)
        for index, entry in enumerate(self._names):
            if entry.icon is None:
                continue
            if not self._shown(index, state):
                continue
            share = sharp[entry.item_index]
            icon, art = entry.icon, self.settings.art
            size = round(icon.w)
            base = self.color("text_dim" if (entry.slot, entry.name) in struck else "text")
            color = mix_color(base, self.color("panel"), art.card_locked_dim * (1 - share))
            block = round(art.card_locked_block_px * (1 - share))
            mask = (
                self._icons.locked_mask(entry.tag, size, block)
                if block > 1
                else self._icons.mask(entry.tag, size)
            )
            image.paste(color, (round(icon.x), round(icon.y)), mask)
            self.art.drawn.append(DrawnArt("item_icon", icon, self.layout.body))

    def card_sharpness_at(self, t: float) -> tuple[float, ...]:
        """Per item: 0 is locked, 1 is sharp. Empty when the board draws no cards."""
        if not self._cards:
            return ()
        plan, sharpen_s = self.plan, self.settings.art.card_sharpen_s
        return tuple(
            card_sharpness(
                unlock, len(plan.clues), plan.first_new_clue, plan.highlight_new, t, sharpen_s
            )
            for unlock in plan.item_unlocks
        )

    def _draw_cross_outs(self, draw: ImageDraw.ImageDraw, state: CaseScreenState) -> None:
        struck = self.crossed_names(state)
        for entry in self._names:
            share = struck.get((entry.slot, entry.name), 0.0)
            if share:
                middle = entry.box.y + entry.font.size * 0.7
                end = entry.box.x - 4 + (entry.font.getlength(entry.name) + 8) * share
                draw.line(
                    (entry.box.x - 4, middle, end, middle), fill=self.color("bar_low"), width=5
                )
