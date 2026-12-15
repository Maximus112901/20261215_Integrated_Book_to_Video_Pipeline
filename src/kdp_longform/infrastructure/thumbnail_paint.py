"""Small drawing helpers that the thumbnail's card and composer share."""

from PIL import Image, ImageFilter


def rgb(colour: str) -> tuple[int, int, int]:
    return tuple(int(colour[i : i + 2], 16) for i in (1, 3, 5))  # type: ignore[return-value]


def silhouette(image: Image.Image, grow_px: int, colour: str, opacity: float = 1.0) -> Image.Image:
    """The shape of `image`, grown by `grow_px` and filled with one colour. Used for outlines,
    glows and shadows. The shape must be `grow_px` clear of the edges of `image`."""
    alpha = image.getchannel("A").point(lambda value: 255 if value > 90 else 0)
    if grow_px:
        alpha = alpha.filter(ImageFilter.MaxFilter(grow_px * 2 + 1))
        alpha = alpha.filter(ImageFilter.GaussianBlur(1))
    layer = Image.new("RGBA", image.size, rgb(colour))
    layer.putalpha(alpha.point(lambda value: round(value * opacity)))
    return layer


def padded(image: Image.Image, pad: int) -> Image.Image:
    out = Image.new("RGBA", (image.width + 2 * pad, image.height + 2 * pad))
    out.paste(image, (pad, pad))
    return out


def place(canvas: Image.Image, layer: Image.Image, x: int, y: int) -> None:
    """Alpha-composite `layer` at (x, y). Unlike `alpha_composite` it accepts a negative place."""
    whole = Image.new("RGBA", canvas.size)
    whole.paste(layer, (x, y))
    canvas.alpha_composite(whole)
