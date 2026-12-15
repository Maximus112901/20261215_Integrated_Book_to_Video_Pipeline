"""Draws the frames of one case file puzzle round (ADR 0009).

It reuses the quiz round's board, badge and word list. The right panel changes with the step, and
the clue sentence builds as the cells that spell it light up.
"""

import math

from pack_contract.clue import clue_letters
from PIL import Image, ImageDraw

from kdp_longform.domain.case_round import CaseRoundPlan, CaseRoundState, case_state_at
from kdp_longform.domain.clue import clue_prefix, leftover_shown, leftover_text
from kdp_longform.domain.layout import Layout
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.pillow_composer import RoundComposer, _clock
from kdp_longform.infrastructure.stage_text import LABEL_HEIGHT, LABEL_SIZE

SPOTLIGHT_WORD_SHARE = 0.6  # of the callout row, left to right: the word, then the clock


class CaseRoundComposer(RoundComposer):
    def __init__(
        self,
        plan: CaseRoundPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: Layout,
        art: ArtPainter | None = None,
        scenery: CaseScenery | None = None,
    ) -> None:
        super().__init__(plan, book_title_badge, settings, theme, fonts, layout, art, scenery)
        self._clue_cells = plan.clue_cells
        self._clue_block = self._wrap(plan.clue, "heading", 56, layout.clue)
        self._note_block = self._wrap(plan.note, "body", 40, layout.note)
        self._leftover = leftover_text(clue_letters(plan.clue))
        self._leftover_block = self._wrap(self._leftover, "heading", 56, layout.clue)

    def frame(self, t: float) -> Image.Image:
        state = case_state_at(self.plan, t, self.settings.camera, self._board_size)
        image = self.frame_for(state, t)
        # Drawn on every frame, not cached with the panel. It keeps the picture moving in steps
        # where nothing else changes (ADR 0008).
        draw = ImageDraw.Draw(image)
        color, fraction = "bar_fill", state.step_progress
        if state.phase in ("establish", "solve"):
            fraction = state.timer_remaining_s / self.plan.solve_s
            if state.timer_remaining_s <= self.settings.timer.low_time_s:
                color = "bar_low"
        elif state.phase == "guess":
            fraction = state.timer_remaining_s / state.countdown_s
            if state.timer_remaining_s <= self.plan.guess_low_s:
                color = "bar_low"
        elif state.spotlight >= 0:
            # One drain across all spotlights, never a refill per word (owner, run 10). The clock
            # text still counts each word's own countdown.
            window_end_s = self.plan.reveal_start_s
            fraction = (window_end_s - t) / self.plan.solve_s
            if (
                state.phase == "countdown"
                and state.timer_remaining_s <= self.plan.spotlights[state.spotlight].low_s
            ):
                color = "bar_low"
        # No minimum width: a bar that stops shrinking near the end would freeze the picture.
        self._draw_bar(draw, 0, fraction, color, min_width=0)
        return image

    def found_times_s(self) -> tuple[float, ...]:
        return self.plan.found_times_s

    def vignette_hides_at_s(self) -> float | None:
        # The clue builds large across the panel, so the vignette leaves just before it.
        return self.plan.lit_start_s

    def _panel_image(self, state: CaseRoundState) -> Image.Image:
        seconds = math.ceil(state.timer_remaining_s)
        found = {placement.display for placement, _ in state.sweeps}
        key = (state.phase, seconds, len(found), state.clue_lit, state.spotlight)
        cached = self._panel_cache.get(key)
        if cached is not None:
            return cached
        image, draw, shift = self._new_panel()
        self._draw_headings(draw, shift)
        if state.phase in ("leftover", "guess"):
            self._draw_leftover(draw, shift, state, seconds)
        elif state.phase in ("clue", "note"):
            self._draw_clue(draw, shift, state)
        else:
            self._draw_search(draw, shift, state, found, seconds)
        return self._keep_panel(key, image)

    def _draw_search(
        self, draw, shift, state: CaseRoundState, found: set[str], seconds: int
    ) -> None:
        """The word list, with the timer, the answers label or the missing word under it."""
        phase = state.phase
        missing = self.plan.missing_word
        entries = []
        for word in self.plan.words:
            if word in found:
                entries.append((word, "text_dim", True))
            else:
                called_out = phase == "missing" and word == missing
                entries.append((word, "bar_low" if called_out else "text", False))
        self._draw_word_bank(draw, entries, shift)
        if phase == "missing":
            box = self.layout.callout
            label = Rect(box.x, box.y, box.w, LABEL_HEIGHT)
            word_box = Rect(box.x, box.y + LABEL_HEIGHT - 8, box.w, box.h - LABEL_HEIGHT + 8)
            self._draw_line(
                draw, shift, "callout", "Missing word", "body", LABEL_SIZE, label, "text_dim"
            )
            self._draw_line(draw, shift, "callout", missing, "heading", 56, word_box, "bar_low")
            return
        if state.spotlight >= 0:
            self._draw_spotlight(draw, shift, state, seconds)
            return
        answers = phase == "reveal"
        low = not answers and seconds <= self.settings.timer.low_time_s
        self._draw_timer_text(draw, shift, "Answers" if answers else _clock(seconds), low)

    def _draw_spotlight(self, draw, shift, state: CaseRoundState, seconds: int) -> None:
        """The word to find, large, with the countdown under it. The word stays after the find."""
        spotlight = self.plan.spotlights[state.spotlight]
        box = self.layout.callout
        # The word takes the left share of the row and the clock the right share.
        word_w = box.w * SPOTLIGHT_WORD_SHARE
        label = Rect(box.x, box.y, word_w, LABEL_HEIGHT)
        word_box = Rect(box.x, box.y + LABEL_HEIGHT - 8, word_w, box.h - LABEL_HEIGHT + 8)
        clock_box = Rect(box.x + word_w, box.y, box.w - word_w, box.h)
        found = state.phase == "spotlight_reveal"
        self._draw_line(
            draw,
            shift,
            "callout",
            "Found" if found else "Find this word",
            "body",
            LABEL_SIZE,
            label,
            "text_dim",
        )
        self._draw_line(
            draw, shift, "callout", spotlight.placement.display, "heading", 56, word_box, "accent"
        )
        if found:
            return
        low = state.phase == "countdown" and state.timer_remaining_s <= spotlight.low_s
        self._draw_line(
            draw,
            shift,
            "timer",
            _clock(seconds),
            "heading",
            80,
            clock_box,
            "bar_low" if low else "text",
        )

    def _draw_leftover(self, draw, shift, state: CaseRoundState, seconds: int) -> None:
        """The letters of the lit cells so far, and the clock of the guess window."""
        shown = self._leftover[: leftover_shown(state.clue_lit)]
        label = "Guess the sentence" if state.phase == "guess" else "Leftover letters"
        self._draw_block(
            draw,
            shift,
            "leftover",
            label,
            self.layout.clue,
            "heading",
            self._leftover_block,
            self._leftover_block.visible(len(shown)),
        )
        footer = f"Missing word: {self.plan.missing_word}"
        self._draw_line(draw, shift, "missing", footer, "body", 30, self.layout.score, "text")
        if state.phase == "guess":
            low = state.timer_remaining_s <= self.plan.guess_low_s
            self._draw_timer_text(draw, shift, _clock(seconds), low)

    def _draw_clue(self, draw, shift, state: CaseRoundState) -> None:
        shown = " ".join(clue_prefix(self.plan.clue, state.clue_lit).split())
        visible = self._clue_block.visible(len(shown))
        self._draw_block(
            draw,
            shift,
            "clue",
            "Hidden clue",
            self.layout.clue,
            "heading",
            self._clue_block,
            visible,
        )
        if state.phase == "note":
            block = self._note_block
            self._draw_block(
                draw, shift, "note", "Case note", self.layout.note, "body", block, list(block.lines)
            )
        footer = f"Missing word: {self.plan.missing_word}"
        self._draw_line(draw, shift, "missing", footer, "body", 30, self.layout.score, "text")

    def _draw_marks(
        self, draw: ImageDraw.ImageDraw, state: CaseRoundState, box: Rect, scale: float
    ) -> None:
        # Clue cells light only after the word reveals, so the overlay already exists then.
        super()._draw_marks(draw, state, box, scale)
        color = (*self.color("clue_highlight"), self.theme.alphas["clue_highlight_alpha"])
        for row, col in self._clue_cells[: state.clue_lit]:
            area = self.clue_mark(row, col)
            corners = (
                (area.x - box.x) * scale,
                (area.y - box.y) * scale,
                (area.right - box.x) * scale,
                (area.bottom - box.y) * scale,
            )
            draw.rounded_rectangle(corners, radius=area.w * scale * 0.22, fill=color)

    def clue_mark(self, row: int, col: int) -> Rect:
        """The mark on one clue cell, in board-local pixels. It stays inside the cell."""
        cell = self.geometry.cell_rect(row, col)
        inset = cell.w * 0.07
        return Rect(cell.x + inset, cell.y + inset, cell.w - 2 * inset, cell.h - 2 * inset)
