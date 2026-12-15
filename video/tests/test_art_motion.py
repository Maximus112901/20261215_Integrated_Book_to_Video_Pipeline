"""Camera box for art, keyframe tracks and the tilt bounds: pure functions of time."""

import math

import pytest

from kdp_longform.domain.art_motion import (
    Keyframe,
    Track,
    centered,
    fade_window,
    ramp,
    tilted_bounds,
    wave,
)
from kdp_longform.domain.camera import clamp_rect
from kdp_longform.domain.settings import Rect

# ----- clamp_rect -----


def test_a_four_by_three_scene_in_a_sixteen_by_nine_frame_loses_top_and_bottom():
    box = clamp_rect(1200, 900, 1.0, 2400, 1800, 1920, 1080, max_zoom=2.0)
    assert box.w == pytest.approx(2400)
    assert box.h == pytest.approx(2400 * 9 / 16)
    assert box.x == 0
    assert box.y == pytest.approx((1800 - 1350) / 2)  # centred on the middle of the scene


def test_a_square_scene_in_a_sixteen_by_nine_frame():
    box = clamp_rect(512, 512, 1.0, 1024, 1024, 1920, 1080, max_zoom=2.0)
    assert (box.w, box.h) == (pytest.approx(1024), pytest.approx(576))


def test_the_box_always_has_the_frames_shape():
    for zoom in (1.0, 1.3, 1.9):
        box = clamp_rect(900, 700, zoom, 2400, 1800, 1920, 1080, max_zoom=2.0)
        assert box.w / box.h == pytest.approx(1920 / 1080)


def test_zoom_shrinks_the_box_and_is_clamped_to_the_range():
    full = clamp_rect(1200, 900, 1.0, 2400, 1800, 1920, 1080, max_zoom=1.5)
    half = clamp_rect(1200, 900, 1.5, 2400, 1800, 1920, 1080, max_zoom=1.5)
    assert half.w == pytest.approx(full.w / 1.5)
    too_far = clamp_rect(1200, 900, 9.0, 2400, 1800, 1920, 1080, max_zoom=1.5)
    assert too_far.w == pytest.approx(half.w)
    below = clamp_rect(1200, 900, 0.2, 2400, 1800, 1920, 1080, max_zoom=1.5)
    assert below.w == pytest.approx(full.w)


@pytest.mark.parametrize("centre", [(-500, -500), (0, 0), (2400, 1800), (9000, 9000), (300, 1700)])
def test_the_box_never_leaves_the_picture(centre):
    for zoom in (1.0, 1.25, 1.5):
        box = clamp_rect(*centre, zoom, 2400, 1800, 1920, 1080, max_zoom=1.5)
        assert box.x >= 0 and box.y >= 0
        assert box.right <= 2400 + 1e-9 and box.bottom <= 1800 + 1e-9


def test_a_centre_inside_the_reachable_area_is_kept():
    box = clamp_rect(1000, 800, 1.5, 2400, 1800, 1920, 1080, max_zoom=1.5)
    assert box.x + box.w / 2 == pytest.approx(1000)
    assert box.y + box.h / 2 == pytest.approx(800)


def test_a_tall_frame_in_a_wide_picture_fits_by_height():
    box = clamp_rect(500, 300, 1.0, 1000, 600, 300, 600, max_zoom=1.5)
    assert (box.w, box.h) == (pytest.approx(300), pytest.approx(600))


# ----- Track -----


def test_a_track_holds_before_the_first_and_after_the_last_keyframe():
    track = Track((Keyframe(1.0, 10.0), Keyframe(3.0, 30.0)))
    assert track.value_at(-5) == 10.0
    assert track.value_at(1.0) == 10.0
    assert track.value_at(3.0) == 30.0
    assert track.value_at(99) == 30.0


def test_a_track_eases_between_keyframes():
    track = ramp(0.0, 100.0, 10.0)
    assert track.value_at(5.0) == pytest.approx(50.0)  # the cubic ease is symmetric
    assert track.value_at(1.0) < 10.0  # slow start
    assert track.value_at(9.0) > 90.0  # slow end
    values = [track.value_at(i / 10) for i in range(101)]
    assert values == sorted(values)


def test_a_track_with_three_keyframes_passes_through_the_middle_one():
    track = Track((Keyframe(0, 0.0), Keyframe(2, 5.0), Keyframe(4, 1.0)))
    assert track.value_at(2) == pytest.approx(5.0)
    assert track.value_at(3) == pytest.approx(3.0)  # halfway down, by the symmetric ease


def test_a_track_is_a_pure_function_of_time():
    track = ramp(1.0, 1.12, 30.0)
    assert [track.value_at(t) for t in (3.3, 12.5, 29.9)] == [
        track.value_at(t) for t in (3.3, 12.5, 29.9)
    ]


def test_a_bad_track_is_refused():
    with pytest.raises(ValueError, match="at least one"):
        Track(())
    with pytest.raises(ValueError, match="rise"):
        Track((Keyframe(1, 0.0), Keyframe(1, 1.0)))
    with pytest.raises(ValueError, match="rise"):
        Track((Keyframe(2, 0.0), Keyframe(1, 1.0)))


def test_a_one_keyframe_track_is_constant():
    assert Track((Keyframe(5.0, 7.0),)).value_at(0) == 7.0


# ----- wave, fade, tilt -----


def test_a_wave_stays_within_its_amplitude_and_repeats():
    values = [wave(t / 10, 4.0, 4.0) for t in range(200)]
    assert max(values) <= 4.0 and min(values) >= -4.0
    assert wave(1.3, 4.0, 4.0) == pytest.approx(wave(5.3, 4.0, 4.0))
    assert wave(0.0, 4.0, 4.0) == 0.0


def test_a_fade_rises_at_the_start_and_falls_before_the_hide_time():
    assert fade_window(0.0, 0.8, 10.0, 0.8) == 0.0
    assert fade_window(0.4, 0.8, 10.0, 0.8) == pytest.approx(0.5)
    assert fade_window(5.0, 0.8, 10.0, 0.8) == 1.0
    assert fade_window(9.6, 0.8, 10.0, 0.8) == pytest.approx(0.5)
    assert fade_window(10.0, 0.8, 10.0, 0.8) == 0.0
    assert fade_window(50.0, 0.8, 10.0, 0.8) == 0.0
    assert fade_window(50.0, 0.8, None, 0.8) == 1.0


def test_tilt_bounds_hold_the_turned_picture():
    width, height = tilted_bounds(370, 560, 3.0)
    assert width > 370 and height > 560
    angle = math.radians(3.0)
    assert width == pytest.approx(370 * math.cos(angle) + 560 * math.sin(angle))
    assert tilted_bounds(370, 560, 0.0) == (370, 560)
    assert tilted_bounds(370, 560, -3.0) == pytest.approx(tilted_bounds(370, 560, 3.0))


def test_centered_puts_a_rect_in_the_middle_of_a_box():
    assert centered(Rect(100, 100, 400, 300), 200, 100) == Rect(200, 200, 200, 100)
