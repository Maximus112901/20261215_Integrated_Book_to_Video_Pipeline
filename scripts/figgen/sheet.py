"""A contact sheet: a grid of poses, then a row of faces when the view has a face."""

import html

from .figure import figure_group
from .skeleton import CANVAS_W, layout_for
from .spec import Spec
from .vocab import load_expressions

SCALE = 0.25
PER_ROW = 8
CELL_H = 330


def sheet_svg(
    spec: Spec, poses: dict[str, dict], view: str = "front", held: tuple[str, ...] = ()
) -> str:
    cell_w = CANVAS_W * SCALE
    layout = layout_for(spec)
    parts = []
    rows = -(-len(poses) // PER_ROW)
    for index, (name, pose) in enumerate(poses.items()):
        offset_x, offset_y = (index % PER_ROW) * cell_w, (index // PER_ROW) * CELL_H
        parts.append(
            f'<g transform="translate({offset_x:.1f} {offset_y - layout.top_y * SCALE + 20:.1f}) '
            f'scale({SCALE})">{figure_group(spec, pose, "neutral", view, held)}</g>'
            f'<text x="{offset_x + cell_w / 2:.1f}" y="{offset_y + CELL_H - 12:.1f}" '
            f'font-size="12" text-anchor="middle">{html.escape(name)}</text>'
        )
    row_y = rows * CELL_H
    columns = min(len(poses), PER_ROW)
    if view != "back":
        expressions = load_expressions()
        face_x, face_y = layout.head_centre
        zoom = 100 / 120.0
        for index, expression in enumerate(expressions):
            left = index * cell_w + cell_w / 2 - 50
            # A clip path and a transform, not a nested <svg>: PyMuPDF ignores nested viewports.
            parts.append(
                f'<clipPath id="face{index}">'
                f'<rect x="{left:.1f}" y="{row_y:.1f}" width="100" height="120"/></clipPath>'
                f'<g clip-path="url(#face{index})"><g transform="translate('
                f"{left - (face_x - 60) * zoom:.1f} {row_y - (face_y - 70) * zoom:.1f}) "
                f'scale({zoom:.4f})">{figure_group(spec, None, expression, view)}</g></g>'
                f'<text x="{left + 50:.1f}" y="{row_y + 135:.1f}" font-size="12" '
                f'text-anchor="middle">{html.escape(expression)}</text>'
            )
        columns = max(columns, len(expressions))
    width, height = columns * cell_w, row_y + (145 if view != "back" else 10)
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>{"".join(parts)}</svg>'
    )
