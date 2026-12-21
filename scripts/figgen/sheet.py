"""A contact sheet: one figure per pose in a row, then one face per expression in a row."""

import html
import tomllib
from pathlib import Path

from .figure import EXPRESSIONS, figure_group
from .skeleton import CANVAS_W, layout_for
from .spec import Spec

POSES_FILE = Path(__file__).resolve().parents[2] / "assets" / "rigs" / "poses.toml"
SCALE = 0.25


def load_poses(path: Path = POSES_FILE) -> dict[str, dict[str, float]]:
    """Joint turns per pose from the rigs' shared poses.toml. Hand states are not drawn yet."""
    data = tomllib.loads(path.read_text(encoding="utf-8"))
    return {name: dict(entry.get("turns", {})) for name, entry in data.items()}


def sheet_svg(spec: Spec, poses: dict[str, dict[str, float]]) -> str:
    cell_w = CANVAS_W * SCALE
    columns = max(len(poses), len(EXPRESSIONS))
    layout = layout_for(spec)
    face_x, face_y = layout.head_centre
    parts = []
    for index, (name, turns) in enumerate(poses.items()):
        offset_x = index * cell_w
        parts.append(
            f'<g transform="translate({offset_x:.1f} {-layout.top_y * SCALE + 20:.1f}) '
            f'scale({SCALE})">'
            f"{figure_group(spec, turns)}</g>"
            f'<text x="{offset_x + cell_w / 2:.1f}" y="{(1400 - layout.top_y) * SCALE + 40:.1f}" '
            f'font-size="12" text-anchor="middle">{html.escape(name)}</text>'
        )
    row_y = (1400 - layout.top_y) * SCALE + 70
    for index, expression in enumerate(EXPRESSIONS):
        offset_x = index * cell_w
        # A clip path and a transform, not a nested <svg>: PyMuPDF ignores nested viewports.
        zoom = 100 / 120.0
        left = offset_x + cell_w / 2 - 50
        parts.append(
            f'<clipPath id="face{index}">'
            f'<rect x="{left:.1f}" y="{row_y:.1f}" width="100" height="120"/>'
            f'</clipPath><g clip-path="url(#face{index})"><g transform="translate('
            f"{left - (face_x - 60) * zoom:.1f} {row_y - (face_y - 70) * zoom:.1f}) "
            f'scale({zoom:.4f})">'
            f"{figure_group(spec, {}, expression)}</g></g>"
            f'<text x="{offset_x + cell_w / 2:.1f}" y="{row_y + 135:.1f}" font-size="12" '
            f'text-anchor="middle">{html.escape(expression)}</text>'
        )
    width, height = columns * cell_w, row_y + 145
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {width:.0f} {height:.0f}">'
        f'<rect width="100%" height="100%" fill="#ffffff"/>{"".join(parts)}</svg>'
    )
