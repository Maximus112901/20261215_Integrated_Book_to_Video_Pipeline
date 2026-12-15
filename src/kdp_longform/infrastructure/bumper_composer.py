"""Draws an act bumper: a title and one line over the themed backdrop, with a slow push-in."""

from PIL import Image, ImageDraw

from kdp_longform.domain.camera import ease_in_out_cubic
from kdp_longform.domain.layout import bumper_strip_box
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.pillow_composer import make_backdrop
from kdp_longform.infrastructure.stage_text import _rgb

PUSH_IN = 0.04  # share of the frame the camera crops by the end of the bumper


class BumperComposer:
    def __init__(
        self,
        title: str,
        line: str,
        frames: int,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        art: ArtPainter | None = None,
    ) -> None:
        self._settings = settings
        self._art = art
        self._theme = theme
        self._strip = bumper_strip_box(settings)
        self._frames = max(1, frames)
        width, height = settings.stage.width, settings.stage.height
        top, bottom = _rgb(theme.colors["background_top"]), _rgb(theme.colors["background_bottom"])
        self._layer = make_backdrop(width, height, top, bottom)
        draw = ImageDraw.Draw(self._layer)
        safe = settings.safe_zone.area(settings.stage)
        self.drawn_text: list[Rect] = []
        for text, role, size, color, y in (
            (title, "heading", 120, theme.colors["accent"], height * 0.40),
            (line, "body", 52, theme.colors["text"], height * 0.58),
        ):
            font = fonts.load(theme.fonts[role], size)
            while font.getlength(text) > safe.w * 0.8 and size > 20:
                size -= 4
                font = fonts.load(theme.fonts[role], size)
            draw.text((width / 2, y), text, font=font, fill=_rgb(color), anchor="mm")
            left, upper, right, lower = draw.textbbox((width / 2, y), text, font=font, anchor="mm")
            self.drawn_text.append(Rect(left, upper, right - left, lower - upper))

    def frame(self, index: int) -> Image.Image:
        width, height = self._layer.size
        progress = ease_in_out_cubic(index / self._frames)
        inset_x, inset_y = width * PUSH_IN * progress / 2, height * PUSH_IN * progress / 2
        image = self._layer.resize(
            (width, height),
            Image.Resampling.BICUBIC,
            box=(inset_x, inset_y, width - inset_x, height - inset_y),
        )
        if self._art is not None and self._art.has_scene:
            self._art.drawn.clear()
            self._art.paint_strip(image, self._strip, index / self._settings.stage.fps)
        return image
