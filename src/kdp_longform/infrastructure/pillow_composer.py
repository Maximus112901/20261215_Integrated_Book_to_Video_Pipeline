"""Draws the frames of one word-search round with Pillow (ADR 0001, ADR 0004).

Static parts are drawn once: the background, the board at supersample size and the panel frame.
Each frame crops the board with `Image.resize(box=...)`, draws highlights in stage pixels and
pastes a small cached panel image.
"""

import math

from PIL import Image, ImageDraw, ImageFilter

from kdp_longform.domain.book import Placement
from kdp_longform.domain.geometry import GridGeometry
from kdp_longform.domain.layout import Layout
from kdp_longform.domain.round_plan import RoundPlan, RoundState, camera_box, state_at
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.case_art import draw_frame
from kdp_longform.infrastructure.case_scenery import CaseScenery
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.stage_text import StagePainter

LETTER_SHARE = 0.56  # a grid letter is this share of its cell tall, counting the font's full height
RESAMPLE = {"bicubic": Image.Resampling.BICUBIC, "lanczos": Image.Resampling.LANCZOS}


def make_backdrop(width: int, height: int, top, bottom) -> Image.Image:
    """A vertical gradient with a soft dark vignette. Deterministic: no noise."""
    gradient = Image.linear_gradient("L").resize((width, height))
    image = Image.composite(
        Image.new("RGB", (width, height), bottom), Image.new("RGB", (width, height), top), gradient
    )
    vignette = Image.new("L", (width, height), 255)
    ImageDraw.Draw(vignette).ellipse(
        (-width * 0.15, -height * 0.25, width * 1.15, height * 1.25), fill=0
    )
    vignette = vignette.filter(ImageFilter.GaussianBlur(160)).point(lambda value: value * 0.5)
    return Image.composite(Image.new("RGB", (width, height), (0, 0, 0)), image, vignette)


class RoundComposer(StagePainter):
    def __init__(
        self,
        plan: RoundPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: Layout,
        art: ArtPainter | None = None,
        scenery: CaseScenery | None = None,
    ) -> None:
        super().__init__(book_title_badge, settings, theme, fonts, layout, art)
        self.plan = plan
        self.scenery = scenery
        self._board_size = int(layout.board.w)
        self._supersample = settings.camera.supersample
        # Geometry in board-local pixels, used for the camera and highlights.
        grid_px = self._board_size * settings.layout.grid_fill
        offset = (self._board_size - grid_px) / 2
        self.geometry = GridGeometry(Rect(offset, offset, grid_px, grid_px), plan.grid.size)
        self._resample = RESAMPLE[settings.camera.resample]
        self._background = self._draw_background()
        self._board_layer = self._draw_board_layer()
        self._panel_cache: dict[tuple, Image.Image] = {}
        self._panel_left = int(layout.board.right + settings.layout.panel_gap // 2)

    # ----- static layers -----

    def _draw_background(self) -> Image.Image:
        size = (self.settings.stage.width, self.settings.stage.height)
        if self.scenery is None:
            image = make_backdrop(
                *size, self.color("background_top"), self.color("background_bottom")
            )
        else:
            image = self.scenery.soft_backdrop(size).copy()
        draw = ImageDraw.Draw(image)
        board = self.layout.board
        draw.rounded_rectangle(
            (board.x - 6, board.y - 6, board.right + 6, board.bottom + 6),
            radius=8,
            outline=self.color("accent"),
            width=4,
        )
        panel_box = Rect(
            self.layout.header.x - 24,
            self.layout.header.y - 12,
            self.settings.stage.width
            - self.layout.header.x
            + 24
            - self.settings.safe_zone.margin // 2,
            self.layout.badge.bottom - self.layout.header.y + 24,
        )
        if self.scenery is not None:
            self.scenery.panel(image, panel_box, self.color("panel"))
            frame_style = self.scenery.look.frame_style
            draw_frame(image, panel_box, frame_style, self.theme.colors["accent"])
            self._draw_badge(ImageDraw.Draw(image))
            return image
        panel = Image.new("RGBA", image.size, (0, 0, 0, 0))
        ImageDraw.Draw(panel).rounded_rectangle(
            (panel_box.x, panel_box.y, panel_box.right, panel_box.bottom),
            radius=18,
            fill=(*self.color("panel"), 200),
        )
        image.paste(Image.alpha_composite(image.convert("RGBA"), panel).convert("RGB"))
        self._draw_badge(ImageDraw.Draw(image))
        return image

    def _draw_board_layer(self) -> Image.Image:
        side = self._board_size * self._supersample
        layer = Image.new("RGB", (side, side), self.color("board_paper"))
        draw = ImageDraw.Draw(layer)
        size = self.plan.grid.size
        scale = self._supersample
        cell = self.geometry.cell * scale
        origin = self.geometry.board.x * scale
        line = self.color("grid_line")
        for i in range(size + 1):
            at = round(origin + i * cell)
            start, end = round(origin), round(origin + size * cell)
            draw.line((at, start, at, end), fill=line, width=2 * scale)
            draw.line((start, at, end, at), fill=line, width=2 * scale)
        font = self._font("letter", int(cell * LETTER_SHARE))
        for row, text in enumerate(self.plan.grid.rows):
            for col, letter in enumerate(text.upper()):
                draw.text(
                    (origin + (col + 0.5) * cell, origin + (row + 0.5) * cell),
                    letter,
                    font=font,
                    fill=self.color("letter"),
                    anchor="mm",
                )
        return layer

    def phone_letter_px(self) -> float:
        """The height of a capital letter of the grid on a phone screen. It counts the zoom at
        which the camera holds, and the scale from the stage to `phone.width_px`."""
        font = self._font("letter", int(self.geometry.cell * self._supersample * LETTER_SHARE))
        _, top, _, bottom = font.getbbox("H")
        scale = self.settings.phone.width_px / self.settings.stage.width
        return (bottom - top) / self._supersample * self._hold_zoom() * scale

    def _hold_zoom(self) -> float:
        """The zoom at which the camera holds while the viewer searches."""
        return self.settings.camera.establish_zoom_end

    # ----- dynamic panel -----

    def _panel_image(self, state: RoundState) -> Image.Image:
        found = {placement.word for placement, _ in state.sweeps}
        seconds = math.ceil(state.timer_remaining_s)
        key = (seconds, state.phase in ("reveal", "recap"), tuple(sorted(found)))
        cached = self._panel_cache.get(key)
        if cached is not None:
            return cached
        image, draw, shift = self._new_panel()
        self._draw_headings(draw, shift)
        entries = [
            (p.display, "text_dim" if p.word in found else "text", p.word in found)
            for p in self.plan.targets
        ]
        self._draw_word_bank(draw, entries, shift)
        answers = state.phase in ("reveal", "recap")
        low = not answers and state.timer_remaining_s <= self.settings.timer.low_time_s
        self._draw_timer_text(draw, shift, "Answers" if answers else _clock(seconds), low)
        fraction = 0.0 if answers else min(1.0, state.timer_remaining_s / state.solve_s)
        self._draw_bar(draw, shift[0], fraction, "bar_low" if low else "bar_fill")
        score = f"Score: add your finds · {state.points_shown} / {self.plan.points_total}"
        self._draw_line(draw, shift, "score", score, "body", 30, self.layout.score, "text")
        return self._keep_panel(key, image)

    def _new_panel(self) -> tuple[Image.Image, ImageDraw.ImageDraw, tuple[int, int]]:
        # The panel is cut from the background so it needs no alpha handling.
        left, width = self._panel_left, self.settings.stage.width - self._panel_left
        image = self._background.crop((left, 0, left + width, self.settings.stage.height))
        self._draw_offset_x = left
        return image, ImageDraw.Draw(image), (-left, 0)

    def _keep_panel(self, key: tuple, image: Image.Image) -> Image.Image:
        self._draw_offset_x = 0
        if len(self._panel_cache) > 400:
            self._panel_cache.clear()
        self._panel_cache[key] = image
        return image

    def _draw_headings(self, draw: ImageDraw.ImageDraw, shift) -> None:
        header, sub = self.layout.header, self.layout.subheader
        self._draw_line(draw, shift, "header", self.plan.title, "heading", 48, header, "accent")
        self._draw_line(draw, shift, "subheader", self.plan.subtitle, "body", 30, sub, "text_dim")

    def _draw_timer_text(self, draw: ImageDraw.ImageDraw, shift, label: str, low: bool) -> None:
        color = "bar_low" if low else "text"
        self._draw_line(draw, shift, "timer", label, "heading", 80, self.layout.timer_text, color)

    def _draw_word_bank(
        self, draw: ImageDraw.ImageDraw, entries: list[tuple[str, str, bool]], shift
    ) -> None:
        """Two columns of (word, colour name, struck through)."""
        box = self.layout.word_bank
        rows = math.ceil(len(entries) / 2)
        row_height = min(56.0, box.h / max(1, rows))
        longest = max((word for word, _, _ in entries), key=len)
        font = self._fit(longest, "body", min(36, int(row_height * 0.8)), box.w / 2 - 24)
        for i, (word, color, struck) in enumerate(entries):
            col, row = divmod(i, rows)
            x = box.x + col * box.w / 2 + shift[0]
            y = box.y + row * row_height
            self.drawn_text.append(
                self._record("word_bank", draw, (x, y), word, font, box, fill=self.color(color))
            )
            if struck:
                width = font.getlength(word)
                mid = y + font.size * 0.7
                draw.line((x - 4, mid, x + width + 4, mid), fill=self.color("accent"), width=4)

    # ----- frames -----

    def frame(self, t: float) -> Image.Image:
        state = state_at(
            self.plan,
            t,
            self.geometry,
            self.settings.camera,
            self.settings.pacing,
            self._board_size,
        )
        return self.frame_for(state, t)

    def vignette_hides_at_s(self) -> float | None:
        """When the vignette must be gone. A quiz round never needs its room back."""
        return None

    def found_times_s(self) -> tuple[float, ...]:
        """When a found word starts to light up. The art window pulses then. A quiz round has
        none yet."""
        return ()

    def frame_for(self, state: RoundState, t: float = 0.0) -> Image.Image:
        image = self._background.copy()
        image.paste(self._panel_image(state), (self._panel_left, 0))
        board = self.layout.board
        box = camera_box(state.camera, self._board_size, self.settings.camera)
        ss = self._supersample
        crop = self._board_layer.resize(
            (self._board_size, self._board_size),
            self._resample,
            box=(box.x * ss, box.y * ss, box.right * ss, box.bottom * ss),
        )
        crop = self._with_highlights(crop, state, box)
        image.paste(crop, (int(board.x), int(board.y)))
        self._paint_art(image, t)
        return image

    def _paint_art(self, image: Image.Image, t: float) -> None:
        """The pictures that move on their own: the vignette and the badge cover."""
        if self.art is None:
            return
        self.art.drawn.clear()
        if self.layout.vignette is not None and self.art.has_scene:
            self.art.paint_vignette(
                image,
                self.layout.vignette,
                t,
                self.color("accent"),
                self.vignette_hides_at_s(),
                self.found_times_s(),
            )
        self.paint_badge_cover(image, t)

    def _with_highlights(self, crop: Image.Image, state: RoundState, box: Rect) -> Image.Image:
        if not state.sweeps:
            return crop
        overlay = Image.new("RGBA", crop.size, (0, 0, 0, 0))
        self._draw_marks(ImageDraw.Draw(overlay), state, box, self._board_size / box.w)
        return Image.alpha_composite(crop.convert("RGBA"), overlay).convert("RGB")

    def _draw_marks(
        self, draw: ImageDraw.ImageDraw, state: RoundState, box: Rect, scale: float
    ) -> None:
        """Highlights in crop pixels: board-local pixels moved to `box` and scaled."""
        width = max(2, round(self.geometry.cell * scale * 0.82))
        color = (*self.color("highlight"), self.theme.alphas["highlight_alpha"])
        for placement, progress in state.sweeps:
            points = self.sweep_points(placement, progress)
            screen = [((x - box.x) * scale, (y - box.y) * scale) for x, y in points]
            _capsule(draw, screen, width, color)

    def sweep_points(self, placement: Placement, progress: float) -> list[tuple[float, float]]:
        """The first cell centre, then the point `progress` of the way to the last centre."""
        path = self.geometry.word_path(placement)
        (x0, y0), (x1, y1) = path[0], path[-1]
        return [(x0, y0), (x0 + (x1 - x0) * progress, y0 + (y1 - y0) * progress)]


def _clock(seconds: int) -> str:
    return f"{seconds // 60:02d}:{seconds % 60:02d}"


def _capsule(draw: ImageDraw.ImageDraw, points, width: int, color) -> None:
    (x0, y0), (x1, y1) = points[0], points[-1]
    draw.line((x0, y0, x1, y1), fill=color, width=width)
    radius = width / 2
    for x, y in ((x0, y0), (x1, y1)):
        draw.ellipse((x - radius, y - radius, x + radius, y + radius), fill=color)
