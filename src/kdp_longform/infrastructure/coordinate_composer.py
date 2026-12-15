"""Draws the frames of one coordinate round: the board with row and column numbers, the word to
find, a clock, then the answer as the word lights up. It reuses the round's board and badge."""

import math

from PIL import Image, ImageDraw

from kdp_longform.domain.coordinate_round import (
    CoordinateRoundPlan,
    CoordinateState,
    answer_text,
    coordinate_state_at,
)
from kdp_longform.domain.layout import Layout
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.pillow_composer import RoundComposer, _clock
from kdp_longform.infrastructure.stage_text import LABEL_HEIGHT, LABEL_SIZE

# The instruction names no "comment": a made_for_kids episode has no comment prompt.
INSTRUCTION = "Name the row and the direction of this word."
WORD_SHARE = 0.6  # of the callout row, left to right: the word, then the clock
NUMBER_SHARE = 0.34  # an edge number is this share of a cell tall


class CoordinateRoundComposer(RoundComposer):
    def __init__(
        self,
        plan: CoordinateRoundPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: Layout,
        art: ArtPainter | None = None,
        scenery: CaseScenery | None = None,
    ) -> None:
        super().__init__(plan, book_title_badge, settings, theme, fonts, layout, art, scenery)
        # The text sits beside the art window, never under it.
        bank = layout.word_bank
        self._text_box = Rect(bank.x, layout.clue.y, bank.w, layout.clue.h)
        self._instruction = self._wrap(INSTRUCTION, "body", 40, self._text_box)
        self._answer = self._wrap(answer_text(plan.target), "heading", 52, self._text_box)

    def _draw_board_layer(self) -> Image.Image:
        """The board, with the row numbers at the left and the column numbers at the top."""
        layer = super()._draw_board_layer()
        draw = ImageDraw.Draw(layer)
        scale = self._supersample
        cell = self.geometry.cell * scale
        origin = self.geometry.board.x * scale
        font = self._font("body", int(cell * NUMBER_SHARE))
        color = self.color("letter")
        for i in range(self.plan.grid.size):
            middle = origin + (i + 0.5) * cell
            draw.text((origin / 2, middle), str(i + 1), font=font, fill=color, anchor="mm")
            draw.text((middle, origin / 2), str(i + 1), font=font, fill=color, anchor="mm")
        return layer

    def _hold_zoom(self) -> float:
        return 1.0  # the camera never pushes in, so the edge numbers stay visible

    def frame(self, t: float) -> Image.Image:
        state = coordinate_state_at(self.plan, t, self._board_size)
        image = self.frame_for(state, t)
        draw = ImageDraw.Draw(image)
        color, fraction = "bar_fill", state.step_progress
        if state.phase == "countdown":
            fraction = state.timer_remaining_s / self.plan.countdown_s
            if state.timer_remaining_s <= self.plan.low_s:
                color = "bar_low"
        # No minimum width: a bar that stops shrinking near the end would freeze the picture.
        self._draw_bar(draw, 0, fraction, color, min_width=0)
        return image

    def found_times_s(self) -> tuple[float, ...]:
        return (self.plan.found_s,)

    def _panel_image(self, state: CoordinateState) -> Image.Image:
        seconds = math.ceil(state.timer_remaining_s)
        key = (state.phase, seconds)
        cached = self._panel_cache.get(key)
        if cached is not None:
            return cached
        image, draw, shift = self._new_panel()
        self._draw_headings(draw, shift)
        found = state.phase == "reveal"
        label, block = ("Answer", self._answer) if found else ("Where is it?", self._instruction)
        self._draw_block(
            draw, shift, "clue", label, self._text_box, "heading" if found else "body", block,
            list(block.lines),
        )  # fmt: skip
        box = self.layout.callout
        word_w = box.w * WORD_SHARE
        label_box = Rect(box.x, box.y, word_w, LABEL_HEIGHT)
        word_box = Rect(box.x, box.y + LABEL_HEIGHT - 8, word_w, box.h - LABEL_HEIGHT + 8)
        self._draw_line(
            draw, shift, "callout", "Found" if found else "Find this word", "body", LABEL_SIZE,
            label_box, "text_dim",
        )  # fmt: skip
        word = self.plan.target.display
        self._draw_line(draw, shift, "callout", word, "heading", 56, word_box, "accent")
        if not found:
            clock_box = Rect(box.x + word_w, box.y, box.w - word_w, box.h)
            low = state.phase == "countdown" and state.timer_remaining_s <= self.plan.low_s
            self._draw_line(
                draw, shift, "timer", _clock(seconds), "heading", 80, clock_box,
                "bar_low" if low else "text",
            )  # fmt: skip
        return self._keep_panel(key, image)
