"""Colour to grey for interior art (ADR 0024): by lightness only, since hue is lost in grey.

Standard library only, so trace.py can use it without the project and the tests without Pillow.
The six steps are the build's too (puzzlebook/design/interior_art.py); a test keeps them equal.
"""

GREYS = ["#000000", "#595959", "#949494", "#C7C7C7", "#E5E5E5", "#FFFFFF"]
# How far green must exceed red and blue to be the generated ground, not a grey of the object.
GREEN_KEY_MARGIN = 40


def lightness(red: int, green: int, blue: int) -> float:
    """CIE L* (0 to 100) of an sRGB colour."""

    def linear(channel: int) -> float:
        share = channel / 255
        return share / 12.92 if share <= 0.04045 else ((share + 0.055) / 1.055) ** 2.4

    luminance = 0.2126 * linear(red) + 0.7152 * linear(green) + 0.0722 * linear(blue)
    if luminance <= (6 / 29) ** 3:
        return luminance * (29 / 3) ** 3
    return 116 * luminance ** (1 / 3) - 16


_STEPS = [
    (lightness(*(int(grey[start : start + 2], 16) for start in (1, 3, 5))), grey) for grey in GREYS
]


def nearest_grey(red: int, green: int, blue: int) -> str:
    own = lightness(red, green, blue)
    return min(_STEPS, key=lambda step: abs(step[0] - own))[1]


def is_key_green(red: int, green: int, blue: int) -> bool:
    return green - max(red, blue) > GREEN_KEY_MARGIN
