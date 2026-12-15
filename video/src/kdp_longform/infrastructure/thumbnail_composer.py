"""Puts the thumbnail together: backdrop, grid card with one circled word, the detective with a
sticker outline, and either at most three words or a "?" badge.

Every main part casts a soft shadow or a glow. Where each part sits comes from the layout's plan in
`config/release.toml`. `grid-right` mirrors the places, not the art.
"""

import math
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from kdp_longform.application.release_settings import (
    LAYOUTS,
    SETTING_CUES,
    BannerStyle,
    LayoutPlan,
    ThumbnailSettings,
)
from kdp_longform.application.thumbnail_grid import GridCrop
from kdp_longform.domain.errors import PlanError
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.thumbnail_backdrop import backdrop
from kdp_longform.infrastructure.thumbnail_card import Card, draw_card
from kdp_longform.infrastructure.thumbnail_paint import padded, place, rgb, silhouette

EDGE_PX = 24  # the circled word stays at least this far inside the picture
GLOW_PX = 26
PAD_PX = 90  # room for outlines, glows and shadows round a part
GLOW_Y_PX = 330
TEXT_Y_PX = 76
TEXT_MAX_WIDTH_PX = 620
BADGE_PX = 200
EDGE_LINE_PX = 8  # the thin line of a banner on the side that faces the picture
BANNER_STROKE_PX = 5


@dataclass(frozen=True)
class ThumbnailLook:
    hue: str  # a key of the configured hues
    setting: str  # one of SETTING_CUES
    text: str  # "" for no text
    badge: bool  # the "?" badge, drawn when there is no text
    layout: str
    banner: str = ""  # a key of the configured banners, "" for none. Needs text


class ThumbnailComposer:
    def __init__(self, settings: ThumbnailSettings, fonts: FontRegistry) -> None:
        self._set = settings
        self._fonts = fonts

    def compose(self, crop: GridCrop, detective: Image.Image, look: ThumbnailLook) -> Image.Image:
        if look.layout not in LAYOUTS:
            raise PlanError(f"thumbnail layout {look.layout!r} is not one of {list(LAYOUTS)}")
        if look.hue not in self._set.hues:
            raise PlanError(f"thumbnail hue {look.hue!r} is not in config")
        if look.setting not in SETTING_CUES:
            raise PlanError(f"thumbnail setting {look.setting!r} is not in {list(SETTING_CUES)}")
        if look.banner and look.banner not in self._set.banners:
            raise PlanError(f"thumbnail banner {look.banner!r} is not in config")
        plan = self._set.layouts[look.layout]
        banner = self._set.banners[look.banner] if look.banner and look.text else None
        size = (self._set.width, self._set.height)
        hue = self._set.hues[look.hue]
        focus = (plan.detective_centre_x_px, plan.glow_y_px)
        canvas = backdrop(size, hue, look.setting, focus, mirrored=plan.mirrored)
        card = draw_card(crop, self._set, self._fonts)
        if plan.card_in_front:
            self._draw_detective(canvas, detective, plan)
            self._draw_card(canvas, card, plan, banner)
        else:
            self._draw_card(canvas, card, plan, banner)
            self._draw_detective(canvas, detective, plan)
        if banner:
            self._draw_banner(canvas, look.text, banner)
        elif look.text:
            self._draw_text(canvas, look.text, plan.text_left)
        elif look.badge:
            self._draw_badge(canvas, plan.text_left)
        return canvas.convert("RGB")

    def _draw_card(
        self, canvas: Image.Image, card: Card, plan: LayoutPlan, banner: BannerStyle | None
    ) -> None:
        settings = self._set
        mirrored = plan.mirrored
        tilt = settings.card_tilt_deg * (-1 if mirrored else 1)
        image, cells = card.image, card.word_cells
        if plan.card_scale != 1.0:
            scaled = (round(image.width * plan.card_scale), round(image.height * plan.card_scale))
            image = image.resize(scaled, Image.Resampling.LANCZOS)
            cells = tuple((x * plan.card_scale, y * plan.card_scale) for x, y in cells)
        turned = image.rotate(tilt, resample=Image.Resampling.BICUBIC, expand=True)
        words = [_turned(point, image.size, turned.size, tilt) for point in cells]
        box = turned.getchannel("A").getbbox()
        assert box is not None
        x = plan.card_edge_px - box[0]
        if mirrored:
            x = canvas.width - plan.card_edge_px - box[2]
        y = plan.card_top_px - box[1]
        x, y = self._keep_visible(words, x, y, canvas.size, plan.card_scale, banner)
        shadow = silhouette(padded(turned, PAD_PX), 0, "#000000", settings.shadow_opacity)
        shadow = shadow.filter(ImageFilter.GaussianBlur(settings.shadow_blur_px))
        place(canvas, shadow, x - PAD_PX + 16, y - PAD_PX + 22)
        place(canvas, turned, x, y)

    def _keep_visible(
        self, words, x: int, y: int, size: tuple[int, int], scale: float, banner
    ) -> tuple[int, int]:
        """Move the card until the whole circled word is inside the picture and clear of the
        time stamp. The card may run off an edge, the word may not."""
        reach = self._set.cell_px * 0.55 * scale
        left = min(point[0] for point in words) - reach
        right = max(point[0] for point in words) + reach
        bottom = max(point[1] for point in words) + reach
        x += round(max(0.0, EDGE_PX - (x + left)))
        x -= round(max(0.0, (x + right) - (size[0] - EDGE_PX)))
        floor = size[1] - EDGE_PX
        if x + right > size[0] - self._set.timestamp_width_px:
            floor = size[1] - self._set.timestamp_height_px
        if banner and banner.position == "top":
            top = min(point[1] for point in words) - reach
            y += round(max(0.0, self._set.banner_height_px + EDGE_PX - (y + top)))
        elif banner:
            floor = min(floor, size[1] - self._set.banner_height_px - EDGE_PX)
        y -= round(max(0.0, (y + bottom) - floor))
        return x, y

    def _draw_detective(
        self, canvas: Image.Image, detective: Image.Image, plan: LayoutPlan
    ) -> None:
        settings = self._set
        if plan.detective_scale != 1.0:
            scaled = (
                round(detective.width * plan.detective_scale),
                round(detective.height * plan.detective_scale),
            )
            detective = detective.resize(scaled, Image.Resampling.LANCZOS)
        # Only the part that can show is outlined: the legs are below the picture.
        visible = min(detective.height, canvas.height - plan.detective_top_px + PAD_PX)
        figure = padded(detective.crop((0, 0, detective.width, visible)), PAD_PX)
        sticker = silhouette(figure, 11, settings.outline_colour)
        sticker.alpha_composite(silhouette(figure, 7, "#ffffff"))
        sticker.alpha_composite(figure)
        glow = silhouette(figure, GLOW_PX, settings.glow_colour, 0.55)
        glow = glow.filter(ImageFilter.GaussianBlur(28))
        x = plan.detective_centre_x_px - figure.width // 2
        y = plan.detective_top_px - PAD_PX
        place(canvas, glow, x, y)
        place(canvas, sticker, x, y)

    def _draw_text(self, canvas: Image.Image, text: str, at_left: bool) -> None:
        settings = self._set
        size = settings.text_size_px
        probe = ImageDraw.Draw(canvas)
        font = self._fonts.load(settings.font, size)
        while probe.textlength(text, font=font) > TEXT_MAX_WIDTH_PX and size > 40:
            size -= 4
            font = self._fonts.load(settings.font, size)
        text_width = round(probe.textlength(text, font=font))
        layer = Image.new("RGBA", (text_width + 2 * PAD_PX, size + 2 * PAD_PX))
        middle = (layer.width // 2, layer.height // 2)
        ImageDraw.Draw(layer).text(
            (middle[0] + 4, middle[1] + 8), text, font=font, fill="#000000", anchor="mm",
            stroke_width=16, stroke_fill="#000000",
        )  # fmt: skip
        layer = layer.filter(ImageFilter.GaussianBlur(6))
        ImageDraw.Draw(layer).text(
            middle, text, font=font, fill=rgb(settings.text_colour), anchor="mm",
            stroke_width=11, stroke_fill=rgb(settings.outline_colour),
        )  # fmt: skip
        layer = layer.rotate(-3, resample=Image.Resampling.BICUBIC, expand=True)
        centre_x = canvas.width - 40 - text_width // 2
        centre_x = canvas.width - centre_x if at_left else centre_x
        place(canvas, layer, centre_x - layer.width // 2, TEXT_Y_PX - layer.height // 2)

    def _draw_banner(self, canvas: Image.Image, text: str, style: BannerStyle) -> None:
        """A bar across the picture. The longest word has its own colour. A bar at the bottom
        keeps its words left of the time stamp that YouTube lays over the corner."""
        settings = self._set
        height = settings.banner_height_px
        at_top = style.position == "top"
        bar = Image.new("RGBA", (canvas.width, height), rgb(style.fill))
        edge_y = height - EDGE_LINE_PX if at_top else 0
        ImageDraw.Draw(bar).rectangle(
            (0, edge_y, canvas.width, edge_y + EDGE_LINE_PX - 1), fill=rgb(style.edge)
        )
        margin = 40
        room = canvas.width - 2 * margin - (0 if at_top else settings.timestamp_width_px)
        probe = ImageDraw.Draw(bar)
        size = settings.banner_text_size_px
        font = self._fonts.load(settings.font, size)
        while probe.textlength(text, font=font) > room and size > 40:
            size -= 4
            font = self._fonts.load(settings.font, size)
        words = text.split()
        keyword = keyword_index(words)
        space = probe.textlength(" ", font=font)
        widths = [probe.textlength(word, font=font) for word in words]
        x = (canvas.width - (sum(widths) + space * (len(words) - 1))) / 2 if at_top else margin
        middle = (height - EDGE_LINE_PX) / 2 + (0 if at_top else EDGE_LINE_PX)
        placed = []
        for index, word in enumerate(words):
            colour = style.keyword_colour if index == keyword else style.text_colour
            placed.append((word, x, rgb(colour)))
            x += widths[index] + space
        shadow = Image.new("RGBA", bar.size)
        for word, left, _ in placed:
            ImageDraw.Draw(shadow).text(
                (left + 3, middle + 6), word, font=font, fill=(0, 0, 0, 150), anchor="lm",
                stroke_width=BANNER_STROKE_PX, stroke_fill=(0, 0, 0, 150),
            )  # fmt: skip
        bar.alpha_composite(shadow.filter(ImageFilter.GaussianBlur(4)))
        for word, left, colour in placed:
            ImageDraw.Draw(bar).text(
                (left, middle), word, font=font, fill=colour, anchor="lm",
                stroke_width=BANNER_STROKE_PX, stroke_fill=rgb(style.outline),
            )  # fmt: skip
        place(canvas, bar, 0, 0 if at_top else canvas.height - height)

    def _draw_badge(self, canvas: Image.Image, at_left: bool) -> None:
        settings = self._set
        badge = Image.new("RGBA", (BADGE_PX, BADGE_PX))
        draw = ImageDraw.Draw(badge)
        draw.ellipse((10, 10, 190, 190), fill=rgb(settings.outline_colour))
        draw.ellipse((20, 20, 180, 180), fill=rgb(settings.badge_colour))
        font = self._fonts.load(settings.font, 130)
        draw.text((100, 104), "?", font=font, fill="#ffffff", anchor="mm")
        badge = badge.rotate(-10, resample=Image.Resampling.BICUBIC)
        place(canvas, badge, 20 if at_left else canvas.width - BADGE_PX - 20, 20)


def keyword_index(words: list[str]) -> int:
    """The longest word. A tie goes to the later word, which is usually the noun of a question
    ("WHO DID IT?" colours DID, "WHO IS GUILTY?" colours GUILTY)."""
    return max(range(len(words)), key=lambda i: (len(words[i].strip("?!.,")), i))


def _turned(point, before, after, degrees: float) -> tuple[float, float]:
    """Where a point of a picture lands after `Image.rotate(degrees, expand=True)`."""
    turn = math.radians(degrees)
    x, y = point[0] - before[0] / 2, point[1] - before[1] / 2
    return (
        after[0] / 2 + x * math.cos(turn) + y * math.sin(turn),
        after[1] / 2 - x * math.sin(turn) + y * math.cos(turn),
    )


def side_by_side(default: Image.Image, phone: Image.Image) -> Image.Image:
    """The full picture and the phone version in one file, for the review folder."""
    gap = 24
    size = (default.width + phone.width + 3 * gap, default.height + 2 * gap)
    sheet = Image.new("RGB", size, "#808080")
    sheet.paste(default, (gap, gap))
    sheet.paste(phone, (default.width + 2 * gap, gap))
    return sheet


def save_png(image: Image.Image, out: Path, max_bytes: int) -> None:
    out.parent.mkdir(parents=True, exist_ok=True)
    image.save(out, optimize=True)
    if out.stat().st_size > max_bytes:
        raise PlanError(f"{out.name} is {out.stat().st_size} bytes, over the {max_bytes} limit")
