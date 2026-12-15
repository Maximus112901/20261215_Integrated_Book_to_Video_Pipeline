"""The build check for the flat, outline-free cover style (ADR 0023).

Flat means colour and shape only: no outline, gradient, filter or transparency, words that stand
out from what is behind them, and art that stands out from the field. The art has no card, so
nothing else separates it from the background. These are design rules of this project, not KDP
rules, so the thresholds live here and not in config.toml.
"""

import xml.etree.ElementTree as ElementTree

from puzzlebook.core.cover_pdf import Palette
from puzzlebook.design.colour import colour_difference, contrast_ratio
from puzzlebook.design.texture import mix_colour

# WCAG 2.2 SC 1.4.3 asks 3:1 for large text. Borrowed as a floor for cover words; not a claim of
# WCAG conformance (the badge's small word is held to the same floor).
MIN_TEXT_CONTRAST = 3.0
# CIEDE2000. A judgement, no source: high enough to refuse one blue on another blue.
MIN_COLOUR_STEP = 20.0
RAY_MIX = 0.12  # a sunburst wedge: the background mixed this far toward black
FORBIDDEN_ELEMENTS = frozenset(
    {"linearGradient", "radialGradient", "filter", "mask", "pattern", "style"}
)
# CSS could set a stroke or a fill where this check does not look, so flat art may not use it.
FORBIDDEN_ATTRIBUTES = frozenset({"style", "class"})
OPACITY_ATTRIBUTES = frozenset({"opacity", "fill-opacity"})
PAINTED_SHAPES = frozenset({"path", "rect", "circle", "ellipse", "polygon", "polyline", "text"})


class FlatStyleError(ValueError):
    """The design breaks a flat-style rule."""


def ray_colour(background: str) -> str:
    return mix_colour(background, "#000000", RAY_MIX)


def check_text_contrast(palette: Palette, title_accent: bool) -> None:
    pairs = [
        ("text", palette.text, "background", palette.background),
        ("on_accent", palette.on_accent, "accent", palette.accent),
    ]
    if title_accent:
        pairs.append(("accent (title line)", palette.accent, "background", palette.background))
    for name, ink, ground_name, ground in pairs:
        ratio = contrast_ratio(ink, ground)
        if ratio < MIN_TEXT_CONTRAST:
            raise FlatStyleError(
                f"{name} {ink} on {ground_name} {ground} has contrast {ratio:.2f}:1; "
                f"flat style needs {MIN_TEXT_CONTRAST:g}:1"
            )


def check_art_colours(palette: Palette, art_palette: list[str], art_clue: str | None) -> None:
    """The art's main colour stands off the field, and the clue colour is the clue's alone."""
    main = art_palette[0]
    step = colour_difference(main, palette.background)
    if step < MIN_COLOUR_STEP:
        raise FlatStyleError(
            f"The art's main colour {main} is too close to the background {palette.background} "
            f"(difference {step:.1f}; flat style needs {MIN_COLOUR_STEP:g})"
        )
    if art_clue is None:
        return
    if art_clue.upper() not in {colour.upper() for colour in art_palette}:
        raise FlatStyleError(f"art_clue {art_clue} must be one of the art_palette colours")
    for name in ("background", "accent", "text"):
        other = getattr(palette, name)
        step = colour_difference(art_clue, other)
        if step < MIN_COLOUR_STEP:
            raise FlatStyleError(
                f"art_clue {art_clue} is too close to the {name} colour {other} (difference "
                f"{step:.1f}; the clue colour is kept for the clue and needs {MIN_COLOUR_STEP:g})"
            )


def check_flat_art(svg: str, art_palette: list[str]) -> None:
    """Refuse outlines, effects and any fill outside the art palette. `svg` has passed check_svg."""
    allowed = {colour.upper() for colour in art_palette}

    def walk(element: ElementTree.Element, inherited_fill: str | None) -> None:
        if not isinstance(element.tag, str):
            return
        name = element.tag.rpartition("}")[2]
        if name in FORBIDDEN_ELEMENTS:
            raise FlatStyleError(f"Flat art may not hold <{name}> (solid colour shapes only)")
        for attribute, value in element.attrib.items():
            local = attribute.rpartition("}")[2]
            if local in FORBIDDEN_ATTRIBUTES:
                raise FlatStyleError(
                    f"Flat art may not use the {local!r} attribute; set fill on the shape or group"
                )
            if local == "stroke" and value.strip() != "none":
                raise FlatStyleError(f"Flat art may not have outlines (stroke={value!r})")
            if local in ("filter", "mask"):
                raise FlatStyleError(f"Flat art may not use {local!r}")
            if local in OPACITY_ATTRIBUTES and value.strip() not in ("1", "1.0", "100%"):
                raise FlatStyleError(f"Flat art may not be see-through ({local}={value!r})")
        fill = element.attrib.get("fill", inherited_fill)
        if "fill" in element.attrib and fill != "none" and fill.upper() not in allowed:
            raise FlatStyleError(f"Art fill {fill!r} is not in art_palette")
        # A clip path only cuts a shape; its own fill never reaches the page.
        if name == "clipPath":
            return
        if name in PAINTED_SHAPES and fill is None and "#000000" not in allowed:
            raise FlatStyleError(
                f"A <{name}> has no fill, so it prints black, which is not in art_palette"
            )
        for child in element:
            walk(child, fill)

    walk(ElementTree.fromstring(svg), None)
