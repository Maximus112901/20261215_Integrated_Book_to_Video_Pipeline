"""One timed mini game (ADR 0016): a question, cards or letters, a countdown, then the answer."""

import math

from PIL import Image, ImageDraw

from kdp_longform.domain.acting import card_state
from kdp_longform.domain.case_screen import CaseScreenPlan, screen_state_at
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.pillow_composer import _clock, make_backdrop
from kdp_longform.infrastructure.place_pin import place_pin
from kdp_longform.infrastructure.stage_text import StagePainter

CLOCK_H = 100
SENTENCE_H = 140
GAP = 24
CARD_H = 330
PICTURE = 190
TILE = 120
CELL = 76
NO_SHIFT = (0, 0)


class GameComposer(StagePainter):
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
    ) -> None:
        super().__init__(book_title_badge, settings, theme, fonts, layout, art)
        self.plan = plan
        self.game = plan.game
        self.scenery = scenery
        self._background = self._draw_background()
        self._last: tuple[tuple, Image.Image] | None = None

    def _draw_background(self) -> Image.Image:
        stage = self.settings.stage
        size = (stage.width, stage.height)
        if self.scenery is None:
            image = make_backdrop(
                *size, self.color("background_top"), self.color("background_bottom")
            )
        else:
            image = self.scenery.dark_backdrop(size).copy()
            header, badge = self.layout.header, self.layout.badge
            width = stage.width - 2 * (header.x - 24)
            box = Rect(header.x - 24, header.y - 16, width, badge.bottom - header.y + 28)
            self.scenery.panel(image, box, self.color("panel"))
        draw = ImageDraw.Draw(image)
        header, sub = self.layout.header, self.layout.subheader
        self._draw_line(draw, NO_SHIFT, "header", self.plan.title, "heading", 60, header, "accent")
        self._draw_line(draw, NO_SHIFT, "subheader", self.plan.subtitle, "body", 34, sub, "text")
        self._draw_badge(draw)
        return image

    def _centred(self, draw, name: str, text: str, size: int, box: Rect, color) -> None:
        font = self._fit(text, "heading", size, box.w)
        at = (box.x + (box.w - font.getlength(text)) / 2, box.y)
        self.drawn_text.append(self._record(name, draw, at, text, font, box, fill=color))

    def frame(self, t: float, moving: bool = True) -> Image.Image:
        state = screen_state_at(self.plan, t)
        revealed = t >= self.plan.answer_at_s
        seconds = 0 if revealed else math.ceil(self.plan.answer_at_s - t)
        if self._last is None or self._last[0] != (seconds, revealed):
            content = self._background.copy()
            self._draw_content(content, revealed, seconds)
            self._last = ((seconds, revealed), content)
        image = self._last[1].copy()
        if self.game.kind == "lineup" and self.scenery is not None:
            self._paint_suspects(image, t if moving else 0.0, revealed)
        if not moving:
            return image
        draw = ImageDraw.Draw(image)
        low = not revealed and seconds <= self.settings.timer.low_time_s
        share = state.remaining_s / self.plan.duration_s
        self._draw_bar(draw, 0, share, "bar_low" if low else "bar_fill", min_width=0)
        self.paint_badge_cover(image, t)
        return image

    def _card_box(self, index: int) -> Rect:
        body, count = self.layout.body, len(self.game.cards)
        width = (body.w - (count - 1) * GAP) / count
        return Rect(body.x + index * (width + GAP), body.y + SENTENCE_H + GAP, width, CARD_H)

    def _picture_at(self, box: Rect) -> tuple[int, int]:
        return round(box.x + (box.w - PICTURE) / 2), round(box.y + 28)

    def _paint_suspects(self, image: Image.Image, t: float, revealed: bool) -> None:
        """Pasted per frame, so they breathe and blink. The cleared one looks relieved."""
        stagger = self.settings.case_look.card_stagger_s
        for index, name in enumerate(self.game.cards):
            relieved = revealed and index == self.game.answer_index
            state = card_state(t, index, stagger, relieved, self.settings.character)
            face = self.scenery.portrait(name, PICTURE, state)
            image.paste(face, self._picture_at(self._card_box(index)), face)

    def _draw_content(self, image: Image.Image, revealed: bool, seconds: int) -> None:
        draw = ImageDraw.Draw(image)
        body, game = self.layout.body, self.game
        if game.sentence:
            box = Rect(body.x, body.y + 8, body.w, SENTENCE_H)
            block = self._wrap(game.sentence, "heading", 50, box, 0)
            self._draw_wrapped(draw, NO_SHIFT, "sentence", box, "heading", block, block.lines)
        if game.cards:
            self._draw_cards(image, draw, revealed)
        elif game.letters:
            self._draw_letters(draw, revealed)
        else:
            self._draw_grids(draw, revealed)
        clock = Rect(body.x, body.bottom - CLOCK_H + 8, body.w, CLOCK_H - 8)
        if revealed:
            label = game.answer if game.rows else f"Answer: {game.answer}"
            self._centred(draw, "countdown", label, 72, clock, self.color("accent"))
        else:
            low = seconds <= self.settings.timer.low_time_s
            color = self.color("bar_low" if low else "text")
            self._centred(draw, "countdown", f"Think: {_clock(seconds)}", 72, clock, color)

    def _draw_cards(self, image: Image.Image, draw: ImageDraw.ImageDraw, revealed: bool) -> None:
        game = self.game
        for index, name in enumerate(game.cards):
            box = self._card_box(index)
            lit = revealed and index == game.answer_index
            draw.rounded_rectangle(
                (box.x, box.y, box.right, box.bottom),
                radius=20,
                fill=self.color("panel"),
                outline=self.color("accent" if lit else "text_dim"),
                width=8 if lit else 2,
            )
            if game.kind == "which_room":
                image.paste(self.color("accent"), self._picture_at(box), place_pin(PICTURE))
            label = Rect(box.x + 12, box.y + PICTURE + 58, box.w - 24, 50)
            color = self.color("text_dim" if revealed and not lit else "text")
            self._centred(draw, "card", name, 40, label, color)

    def _draw_letters(self, draw: ImageDraw.ImageDraw, revealed: bool) -> None:
        body, game = self.layout.body, self.game
        shown = game.answer.upper() if revealed else game.letters
        side = min(TILE, (body.w - 8 * len(shown)) / max(1, len(shown)))
        left = body.x + (body.w - len(shown) * (side + 8) + 8) / 2
        top = body.y + (body.h - CLOCK_H - side) / 2
        font = self._font("letter", int(side * 0.6))
        for index, letter in enumerate(shown):
            if letter == " ":
                continue
            x = left + index * (side + 8)
            draw.rounded_rectangle(
                (x, top, x + side, top + side), radius=14, fill=self.color("board_paper")
            )
            if letter == "_":
                line = (x + side * 0.22, top + side * 0.74, x + side * 0.78, top + side * 0.74)
                draw.line(line, fill=self.color("letter"), width=8)
                continue
            middle = (x + side / 2, top + side / 2)
            draw.text(middle, letter, font=font, fill=self.color("letter"), anchor="mm")

    def _draw_grids(self, draw: ImageDraw.ImageDraw, revealed: bool) -> None:
        """Two copies of a grid crop. After the countdown the changed cells get a ring."""
        body, game = self.layout.body, self.game
        side = len(game.rows) * CELL
        gap = 140
        left = body.x + (body.w - 2 * side - gap) / 2
        top = body.y + 24
        font = self._font("letter", int(CELL * 0.56))
        ink = self.color("letter")
        for number, rows in enumerate((game.rows, game.changed_rows)):
            x0 = left + number * (side + gap)
            draw.rounded_rectangle(
                (x0 - 12, top - 12, x0 + side + 12, top + side + 12),
                radius=14,
                fill=self.color("board_paper"),
            )
            for row, letters in enumerate(rows):
                for col, letter in enumerate(letters):
                    middle = (x0 + (col + 0.5) * CELL, top + (row + 0.5) * CELL)
                    draw.text(middle, letter, font=font, fill=ink, anchor="mm")
            if not revealed:
                continue
            for row, col in game.changed:
                x, y = x0 + col * CELL, top + row * CELL
                draw.ellipse((x + 3, y + 3, x + CELL - 3, y + CELL - 3), outline=ink, width=6)
