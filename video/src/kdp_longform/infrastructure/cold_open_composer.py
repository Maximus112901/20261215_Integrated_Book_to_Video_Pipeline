"""Draws the two Pillow pieces of the killer's POV cold open in a full video (ADR 0023, Run B):
the "Remember this?" flash at the middle puzzle and a fake-out's caption over its replay.

Both draw on the beat-7 still: one masked frame of the rendered cold open (its middle), saved
once by `generate` and passed in as a PNG path. The masked and unmasked segments themselves are
HyperFrames clips (see `segment_renderer`); nothing here draws a suspect.
"""

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance

from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.cold_open_plan import REMEMBER_TITLE, PovColdOpenPlan
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import ScreenLayout
from kdp_longform.domain.settings import ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.stage_text import StagePainter

FLASH_ZOOM = 0.04  # the still pushes in by this share over the flash, so no frame is dead
CAPTION_SIZE = 44


def load_pov_still(still: Path | None) -> Image.Image:
    """The beat-7 still as the composers draw it. `generate` renders it once, before segments."""
    if still is None or not Path(still).is_file():
        raise PlanError(
            "a POV cold open needs its beat-7 still (a PNG of the masked cold open's last beat): "
            "render the episode with `generate` so it is made, or run `cold-open` first"
        )
    with Image.open(still) as picture:
        return picture.convert("RGB")


def _push_in(image: Image.Image, zoom: float) -> Image.Image:
    """The stage-centre crop of `image` at `zoom`, stretched back to full size."""
    if zoom <= 1:
        return image.copy()
    width, height = image.size
    margin_x = width * (1 - 1 / zoom) / 2
    margin_y = height * (1 - 1 / zoom) / 2
    crop = (margin_x, margin_y, width - margin_x, height - margin_y)
    return image.resize(image.size, Image.Resampling.BICUBIC, box=crop)


class PovFlashComposer(StagePainter):
    """The frozen beat-7 moment again at the middle puzzle, under its title (ADR 0023)."""

    def __init__(
        self,
        plan: PovColdOpenPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: ScreenLayout,
        duration_s: float,
        still: Path | None = None,
        art: ArtPainter | None = None,
    ) -> None:
        super().__init__(book_title_badge, settings, theme, fonts, layout, art)
        self.plan = plan
        self.duration_s = max(duration_s, 0.001)
        stage = settings.stage
        self._still = load_pov_still(still).resize(
            (stage.width, stage.height), Image.Resampling.LANCZOS
        )

    def frame(self, t: float) -> Image.Image:
        zoom = 1.0 + FLASH_ZOOM * min(1.0, t / self.duration_s)
        image = _push_in(self._still, zoom).convert("RGBA")
        draw = ImageDraw.Draw(image)
        header = self.layout.header
        font = self._fit(REMEMBER_TITLE, "heading", 60, header.w)
        self.drawn_text.append(
            self._record(
                "header",
                draw,
                (header.x, header.y),
                REMEMBER_TITLE,
                font,
                header,
                fill=self.color("accent"),
            )
        )
        self._draw_badge(draw)
        self.paint_badge_cover(image, t)
        return image.convert("RGB")


class PovCaptionComposer(StagePainter):
    """Why a fake-out figure looked guilty, over the dimmed beat-7 still (ADR 0023)."""

    def __init__(
        self,
        plan: CaseScreenPlan,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout: ScreenLayout,
        still: Path | None = None,
        art: ArtPainter | None = None,
    ) -> None:
        super().__init__(book_title_badge, settings, theme, fonts, layout, art)
        self.plan = plan
        stage = settings.stage
        picture = load_pov_still(still).resize(
            (stage.width, stage.height), Image.Resampling.LANCZOS
        )
        self._ground = ImageEnhance.Brightness(picture).enhance(0.45).convert("RGBA")
        self._lines = self._wrap_caption()

    def _wrap_caption(self) -> tuple[tuple[str, object], ...]:
        """(line, font) pairs for the caption, wrapped to the body width. Built once, checked."""
        body = self.layout.body
        font = self._font("body", CAPTION_SIZE)
        lines: list[str] = []
        current = ""
        for word in self.plan.text.split():
            trial = f"{current} {word}".strip()
            if font.getlength(trial) <= body.w:
                current = trial
            else:
                lines.append(current)
                current = word
        if current:
            lines.append(current)
        return tuple((line, font) for line in lines)

    def frame(self, t: float) -> Image.Image:
        image = self._ground.copy()
        draw = ImageDraw.Draw(image)
        body = self.layout.body
        step = CAPTION_SIZE + 14
        top = body.y + (body.h - step * len(self._lines)) / 2
        for i, (line, font) in enumerate(self._lines):
            x = body.x + (body.w - font.getlength(line)) / 2
            self.drawn_text.append(
                self._record(
                    "caption",
                    draw,
                    (x, top + step * i),
                    line,
                    font,
                    body,
                    fill=self.color("text"),
                )
            )
        self._draw_badge(draw)
        self.paint_badge_cover(image, t)
        return image.convert("RGB")
