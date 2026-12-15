"""Colour measures for the cover rules (ADR 0023): WCAG contrast and CIEDE2000 difference.

Colours are "#RRGGBB" strings in sRGB.
"""

import math


def _linear_channels(colour: str) -> tuple[float, float, float]:
    """The linear-light sRGB channels, 0 to 1."""
    values = (int(colour[start : start + 2], 16) / 255 for start in (1, 3, 5))
    return tuple(
        value / 12.92 if value <= 0.04045 else ((value + 0.055) / 1.055) ** 2.4 for value in values
    )


def relative_luminance(colour: str) -> float:
    red, green, blue = _linear_channels(colour)
    return 0.2126 * red + 0.7152 * green + 0.0722 * blue


def contrast_ratio(first: str, second: str) -> float:
    """WCAG 2.2 contrast ratio, from 1 (same luminance) to 21 (black on white)."""
    darker, lighter = sorted((relative_luminance(first), relative_luminance(second)))
    return (lighter + 0.05) / (darker + 0.05)


def to_lab(colour: str) -> tuple[float, float, float]:
    """CIELAB under the D65 white of sRGB."""
    red, green, blue = _linear_channels(colour)
    x = (0.4124 * red + 0.3576 * green + 0.1805 * blue) / 0.95047
    y = 0.2126 * red + 0.7152 * green + 0.0722 * blue
    z = (0.0193 * red + 0.1192 * green + 0.9505 * blue) / 1.08883

    def curve(value: float) -> float:
        if value > (6 / 29) ** 3:
            return value ** (1 / 3)
        return value / (3 * (6 / 29) ** 2) + 4 / 29

    return 116 * curve(y) - 16, 500 * (curve(x) - curve(y)), 200 * (curve(y) - curve(z))


def ciede2000(first: tuple[float, float, float], second: tuple[float, float, float]) -> float:
    """The CIEDE2000 difference of two CIELAB colours, with all weights 1.

    Follows Sharma, Wu and Dalal's implementation notes (REFERENCES); their published test pairs
    are in the tests.
    """
    lightness_1, a_1, b_1 = first
    lightness_2, a_2, b_2 = second
    mean_chroma = (math.hypot(a_1, b_1) + math.hypot(a_2, b_2)) / 2
    boost = 1 + 0.5 * (1 - math.sqrt(mean_chroma**7 / (mean_chroma**7 + 25**7)))
    chroma_1, chroma_2 = math.hypot(boost * a_1, b_1), math.hypot(boost * a_2, b_2)
    hue_1 = math.degrees(math.atan2(b_1, boost * a_1)) % 360
    hue_2 = math.degrees(math.atan2(b_2, boost * a_2)) % 360
    grey = chroma_1 * chroma_2 == 0

    hue_step = 0.0 if grey else hue_2 - hue_1
    if hue_step > 180:
        hue_step -= 360
    elif hue_step < -180:
        hue_step += 360
    delta_lightness = lightness_2 - lightness_1
    delta_chroma = chroma_2 - chroma_1
    delta_hue = 2 * math.sqrt(chroma_1 * chroma_2) * math.sin(math.radians(hue_step / 2))

    mean_lightness = (lightness_1 + lightness_2) / 2
    mean_prime = (chroma_1 + chroma_2) / 2
    mean_hue = hue_1 + hue_2
    if not grey:
        if abs(hue_1 - hue_2) > 180:
            mean_hue += 360 if mean_hue < 360 else -360
        mean_hue /= 2

    hue_weight = (
        1
        - 0.17 * math.cos(math.radians(mean_hue - 30))
        + 0.24 * math.cos(math.radians(2 * mean_hue))
        + 0.32 * math.cos(math.radians(3 * mean_hue + 6))
        - 0.20 * math.cos(math.radians(4 * mean_hue - 63))
    )
    spread = (mean_lightness - 50) ** 2
    lightness_scale = 1 + 0.015 * spread / math.sqrt(20 + spread)
    chroma_scale = 1 + 0.045 * mean_prime
    hue_scale = 1 + 0.015 * mean_prime * hue_weight
    angle = 30 * math.exp(-(((mean_hue - 275) / 25) ** 2))
    rotation = -math.sin(math.radians(2 * angle)) * (
        2 * math.sqrt(mean_prime**7 / (mean_prime**7 + 25**7))
    )
    lightness_term = delta_lightness / lightness_scale
    chroma_term = delta_chroma / chroma_scale
    hue_term = delta_hue / hue_scale
    return math.sqrt(
        lightness_term**2 + chroma_term**2 + hue_term**2 + rotation * chroma_term * hue_term
    )


def colour_difference(first: str, second: str) -> float:
    return ciede2000(to_lab(first), to_lab(second))


def nearest_colour(colour: str, choices: list[str]) -> str:
    return min(choices, key=lambda choice: colour_difference(colour, choice))
