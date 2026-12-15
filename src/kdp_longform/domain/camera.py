"""Camera as a source box inside the board layer. Pure functions of time."""

import math
from dataclasses import dataclass

from kdp_longform.domain.settings import CameraSettings, Rect


def ease_in_out_cubic(progress: float) -> float:
    progress = min(1.0, max(0.0, progress))
    if progress < 0.5:
        return 4 * progress**3
    return 1 - (-2 * progress + 2) ** 3 / 2


@dataclass(frozen=True)
class CameraPose:
    """Box centre and zoom, in board coordinates. Zoom 1 shows the whole board."""

    cx: float
    cy: float
    zoom: float


def clamp_box(cx: float, cy: float, zoom: float, board_size: float, max_zoom: float) -> Rect:
    """The source box for a pose. It never leaves the board, and zoom stays in [1, max_zoom]."""
    zoom = min(max_zoom, max(1.0, zoom))
    side = board_size / zoom
    left = min(board_size - side, max(0.0, cx - side / 2))
    top = min(board_size - side, max(0.0, cy - side / 2))
    return Rect(left, top, side, side)


def blend(start: CameraPose, end: CameraPose, progress: float) -> CameraPose:
    eased = ease_in_out_cubic(progress)
    return CameraPose(
        start.cx + (end.cx - start.cx) * eased,
        start.cy + (end.cy - start.cy) * eased,
        start.zoom + (end.zoom - start.zoom) * eased,
    )


def drift_offset(t: float, settings: CameraSettings, phase: float = 0.0) -> tuple[float, float]:
    """A slow sine drift in board pixels. An amplitude of 0 turns it off (ADR 0008)."""
    angle = 2 * math.pi * t / settings.drift_period_s + phase
    return (
        settings.drift_amplitude_px * math.sin(angle),
        settings.drift_amplitude_px * 0.6 * math.sin(angle * 0.7 + 1.3),
    )


def clamp_rect(
    cx: float,
    cy: float,
    zoom: float,
    source_w: float,
    source_h: float,
    frame_w: float,
    frame_h: float,
    max_zoom: float,
) -> Rect:
    """The box of a picture that fills a frame of another shape, at a zoom and a centre.

    At zoom 1 the box is the largest one with the frame's shape that fits in the picture, so a
    4:3 scene in a 16:9 frame loses its top and bottom. The box never leaves the picture.
    """
    zoom = min(max_zoom, max(1.0, zoom))
    fit = min(source_w / frame_w, source_h / frame_h)  # source pixels per frame pixel at zoom 1
    width, height = frame_w * fit / zoom, frame_h * fit / zoom
    left = min(source_w - width, max(0.0, cx - width / 2))
    top = min(source_h - height, max(0.0, cy - height / 2))
    return Rect(left, top, width, height)
