"""Text, badge and bar drawing shared by every composer. It records where each text lands."""

from dataclasses import dataclass

from PIL import Image, ImageDraw

from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.settings import Rect, ThemeSkin, VideoSettings
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.fonts import FontRegistry

LABEL_SIZE = 30
LABEL_HEIGHT = 44
MIN_TEXT_SIZE = 22
LINE_SPACING = 1.25


@dataclass(frozen=True)
class DrawnText:
    name: str
    box: Rect  # stage pixels
    allowed: Rect  # the layout box it belongs to


@dataclass(frozen=True)
class TextBlock:
    """A sentence wrapped to fit a box. The wrap is fixed, so words never jump while it builds."""

    lines: tuple[str, ...]  # joined with one space, they give the sentence
    size: int

    def visible(self, characters: int) -> list[str]:
        """The lines cut to the first `characters` of the sentence."""
        shown = []
        for line in self.lines:
            shown.append(line[: max(0, characters)])
            characters -= len(line) + 1
        return shown


def _rgb(value: str) -> tuple[int, int, int]:
    return int(value[1:3], 16), int(value[3:5], 16), int(value[5:7], 16)


class StagePainter:
    def __init__(
        self,
        book_title_badge: str,
        settings: VideoSettings,
        theme: ThemeSkin,
        fonts: FontRegistry,
        layout,  # any layout with a `badge` and a `timer_bar` box
        art: ArtPainter | None = None,
    ) -> None:
        self.settings = settings
        self.theme = theme
        self.fonts = fonts
        self.layout = layout
        self.badge_text = book_title_badge
        self.art = art
        self.drawn_text: list[DrawnText] = []
        self._draw_offset_x = 0  # the panel is drawn on a cut-out, so boxes need this shift back

    def color(self, name: str) -> tuple[int, int, int]:
        return _rgb(self.theme.colors[name])

    def _font(self, role: str, size: int):
        return self.fonts.load(self.theme.fonts[role], size)

    # ----- text helpers -----

    def _fit(self, text: str, role: str, size: int, max_width: float):
        while size > 12:
            font = self._font(role, size)
            if font.getlength(text) <= max_width:
                return font
            size -= 2
        return self._font(role, 12)

    def _record(self, name: str, draw: ImageDraw.ImageDraw, xy, text, font, allowed: Rect, **kw):
        draw.text(xy, text, font=font, **kw)
        left, top, right, bottom = draw.textbbox(xy, text, font=font)
        offset = self._draw_offset_x
        return DrawnText(name, Rect(left + offset, top, right - left, bottom - top), allowed)

    def _draw_badge(self, draw: ImageDraw.ImageDraw) -> None:
        box = self.layout.badge
        draw.rounded_rectangle(
            (box.x, box.y, box.right, box.bottom), radius=12, outline=self.color("accent"), width=2
        )
        # With a cover the text moves right. The cover itself is pasted per frame, so it can bob.
        left = box.x + 16
        if self.art is not None and self.art.has_cover:
            left = box.x + (box.h - self.art.thumb_size(self.settings.art.badge_height)[1]) / 2
            left += self.art.thumb_size(self.settings.art.badge_height)[0] + 16
        size = 26
        while True:
            font = self._font("body", size)
            lines = self._badge_lines(font, box.right - 16 - left)
            if len(lines) * (size + 6) <= box.h or size <= 16:
                break
            size -= 2
        step = size + 6
        top = box.y + (box.h - step * len(lines)) / 2
        for i, line in enumerate(lines):
            self.drawn_text.append(
                self._record(
                    "badge",
                    draw,
                    (left, top + step * i),
                    line,
                    font,
                    box,
                    fill=self.color("text_dim"),
                )
            )

    def _badge_lines(self, font, width: float) -> list[str]:
        lines, current = [], ""
        for word in self.badge_text.split(" "):
            trial = f"{current} {word}".strip()
            if font.getlength(trial) <= width:
                current = trial
            else:
                lines.append(current)
                current = word
        lines.append(current)
        return lines

    def paint_badge(self, draw: ImageDraw.ImageDraw) -> None:
        self.drawn_text.clear()
        self._draw_badge(draw)

    def paint_badge_cover(self, image: Image.Image, t: float) -> None:
        """The bobbing cover thumbnail, drawn on each frame after the cached layers."""
        if self.art is not None and self.art.has_cover:
            self.art.paint_badge_cover(image, self.layout.badge, t)

    def _draw_line(
        self, draw, shift, name, text, role, size, box: Rect, color: str, *, right: bool = False
    ) -> None:
        """One line of text at the top of `box`, shrunk to its width, at its left or right edge."""
        font = self._fit(text, role, size, box.w)
        x = box.right - font.getlength(text) if right else box.x
        at = (x + shift[0], box.y)
        self.drawn_text.append(
            self._record(name, draw, at, text, font, box, fill=self.color(color))
        )

    def _draw_bar(
        self,
        draw: ImageDraw.ImageDraw,
        shift_x: float,
        fraction: float,
        color: str,
        min_width: float = 28,
    ) -> None:
        bar = self.layout.timer_bar
        left = bar.x + shift_x
        draw.rounded_rectangle(
            (left, bar.y, left + bar.w, bar.bottom), radius=14, fill=self.color("bar_back")
        )
        width = max(min_width, bar.w * min(1.0, fraction))
        if fraction > 0 and width >= 1:
            draw.rounded_rectangle(
                (left, bar.y, left + width, bar.bottom),
                radius=min(14, width / 2),
                fill=self.color(color),
            )

    def _wrap(
        self, text: str, role: str, size: int, box: Rect, label_height: int = LABEL_HEIGHT
    ) -> TextBlock:
        """The largest size at which the text fits in `box`, under a label if it has one."""
        words = text.split() or [""]
        while size >= MIN_TEXT_SIZE:
            font = self._font(role, size)
            lines = [words[0]]
            for word in words[1:]:
                trial = f"{lines[-1]} {word}"
                if font.getlength(trial) <= box.w:
                    lines[-1] = trial
                else:
                    lines.append(word)
            height = label_height + len(lines) * size * LINE_SPACING
            if height <= box.h and all(font.getlength(line) <= box.w for line in lines):
                return TextBlock(tuple(lines), size)
            size -= 2
        raise PlanError(f"this text does not fit on screen: {text[:60]!r}")

    def _draw_block(
        self, draw, shift, name, label, box: Rect, role, block: TextBlock, lines: list[str]
    ) -> None:
        """A label and the wrapped lines of one sentence."""
        label_box = Rect(box.x, box.y, box.w, LABEL_HEIGHT)
        self._draw_line(draw, shift, name, label, "body", LABEL_SIZE, label_box, "accent")
        self._draw_wrapped(draw, shift, name, box, role, block, lines, top=LABEL_HEIGHT)

    def _draw_wrapped(
        self, draw, shift, name, box: Rect, role, block: TextBlock, lines, top=0, color="text"
    ) -> None:
        font = self._font(role, block.size)
        for i, line in enumerate(lines):
            if line:
                at = (box.x + shift[0], box.y + top + i * block.size * LINE_SPACING)
                self.drawn_text.append(
                    self._record(name, draw, at, line, font, box, fill=self.color(color))
                )
