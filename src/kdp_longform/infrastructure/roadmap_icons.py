"""The icons of the roadmap strip (ADR 0021), drawn from plain shapes so no art file is needed."""

from PIL import ImageDraw

from kdp_longform.domain.settings import Rect


def draw_icon(draw: ImageDraw.ImageDraw, icon: str, box: Rect, color) -> None:
    """One icon inside a square `box`."""
    left, top, size = box.x, box.y, box.w
    line = max(2, int(size * 0.07))

    def at(x: float, y: float) -> tuple[float, float]:
        return (left + x * size, top + y * size)

    def frame(x0: float, y0: float, x1: float, y1: float) -> None:
        draw.rounded_rectangle((*at(x0, y0), *at(x1, y1)), size * 0.08, outline=color, width=line)

    if icon == "grid":
        frame(0.05, 0.05, 0.95, 0.95)
        for step in (0.35, 0.65):
            draw.line((*at(step, 0.05), *at(step, 0.95)), fill=color, width=line)
            draw.line((*at(0.05, step), *at(0.95, step)), fill=color, width=line)
    elif icon == "game":  # a die showing three
        frame(0.1, 0.1, 0.9, 0.9)
        for spot in (0.3, 0.5, 0.7):
            draw.ellipse((*at(spot - 0.07, spot - 0.07), *at(spot + 0.07, spot + 0.07)), fill=color)
    elif icon == "board":  # a clipboard with its lines
        frame(0.15, 0.12, 0.85, 0.95)
        draw.rectangle((*at(0.35, 0.05), *at(0.65, 0.2)), fill=color)
        for row in (0.4, 0.57, 0.74):
            draw.line((*at(0.28, row), *at(0.72, row)), fill=color, width=line)
    elif icon == "vote":  # a person
        draw.ellipse((*at(0.33, 0.06), *at(0.67, 0.4)), outline=color, width=line)
        draw.arc((*at(0.15, 0.48), *at(0.85, 1.28)), 180, 360, fill=color, width=line)
        draw.line((*at(0.15, 0.88), *at(0.85, 0.88)), fill=color, width=line)
    else:  # the reveal: a magnifying glass
        draw.ellipse((*at(0.1, 0.1), *at(0.68, 0.68)), outline=color, width=line * 2)
        draw.line((*at(0.62, 0.62), *at(0.92, 0.92)), fill=color, width=line * 2)
