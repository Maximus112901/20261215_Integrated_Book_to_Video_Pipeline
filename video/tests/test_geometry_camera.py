from dataclasses import replace

import pytest

from kdp_longform.domain.book import Placement
from kdp_longform.domain.camera import CameraPose, blend, clamp_box, drift_offset, ease_in_out_cubic
from kdp_longform.domain.geometry import GridGeometry
from kdp_longform.domain.settings import Rect

DIRECTIONS = [(0, 1), (0, -1), (1, 0), (-1, 0), (1, 1), (1, -1), (-1, 1), (-1, -1)]


@pytest.mark.parametrize(("dr", "dc"), DIRECTIONS)
def test_word_path_follows_every_direction(dr, dc):
    geometry = GridGeometry(Rect(100, 50, 120, 120), 12)  # 10 px cells
    placement = Placement("ABCD", "ABCD", 5, 5, dr, dc)
    path = geometry.word_path(placement)
    assert path[0] == geometry.cell_center(5, 5)
    assert path[-1] == geometry.cell_center(5 + 3 * dr, 5 + 3 * dc)
    assert len(path) == 4
    bbox = geometry.word_bbox(placement)
    for row, col in placement.cells():
        assert geometry.cell_rect(row, col).inside(bbox)


def test_cell_rect_maps_to_stage_pixels_and_rejects_outside():
    geometry = GridGeometry(Rect(100, 50, 120, 120), 12)
    assert geometry.cell_rect(2, 3) == Rect(130, 70, 10, 10)
    with pytest.raises(ValueError):
        geometry.cell_rect(12, 0)


def test_easing_endpoints_and_monotonic():
    assert ease_in_out_cubic(0) == 0
    assert ease_in_out_cubic(1) == 1
    assert ease_in_out_cubic(-3) == 0
    assert ease_in_out_cubic(9) == 1
    values = [ease_in_out_cubic(i / 100) for i in range(101)]
    assert values == sorted(values)


def test_blend_hits_both_ends():
    start, end = CameraPose(0, 0, 1.0), CameraPose(10, 20, 2.0)
    assert blend(start, end, 0) == start
    assert blend(start, end, 1) == end
    assert blend(start, end, 0.5).cx == pytest.approx(5)


@pytest.mark.parametrize(
    ("cx", "cy"), [(0, 0), (888, 0), (0, 888), (888, 888), (-50, 400), (444, 2000)]
)
def test_clamp_keeps_box_inside_board_at_edges_and_corners(cx, cy):
    box = clamp_box(cx, cy, 1.35, 888, 1.35)
    assert box.inside(Rect(0, 0, 888, 888))
    assert box.w == pytest.approx(888 / 1.35)


def test_clamp_limits_zoom_to_range():
    assert clamp_box(444, 444, 5.0, 888, 1.35).w == pytest.approx(888 / 1.35)
    assert clamp_box(444, 444, 0.2, 888, 1.35).w == 888


def test_drift_moves_when_the_amplitude_is_above_zero(settings):
    camera = replace(settings.camera, drift_amplitude_px=6.0)
    offsets = {drift_offset(t, camera) for t in (0, 1, 2, 3, 4)}
    assert len(offsets) == 5


def test_drift_is_off_when_the_amplitude_is_zero(settings):
    camera = replace(settings.camera, drift_amplitude_px=0.0)
    assert {drift_offset(t, camera) for t in (0, 1, 2, 3, 4)} == {(0.0, 0.0)}
