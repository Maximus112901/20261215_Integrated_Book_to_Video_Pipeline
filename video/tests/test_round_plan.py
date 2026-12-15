from dataclasses import replace

import pytest

from kdp_longform.application.still_round import plan_still_round
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.geometry import GridGeometry
from kdp_longform.domain.layout import build_layout, safe_zone_violations
from kdp_longform.domain.round_plan import plan_round, solve_seconds, state_at
from kdp_longform.domain.settings import Rect


def _plan(book, settings, level="normal", count=4):
    return plan_still_round(book, 1, None, level, count, settings)


def _geometry(plan, settings):
    paper = settings.layout.board_size
    grid = paper * settings.layout.grid_fill
    offset = (paper - grid) / 2
    return GridGeometry(Rect(offset, offset, grid, grid), plan.grid.size), paper


def _state(plan, settings, t):
    geometry, paper = _geometry(plan, settings)
    return state_at(plan, t, geometry, settings.camera, settings.pacing, paper)


def test_solve_seconds_follows_the_adr_formula_and_clamps(settings):
    # 4 targets, 13x13 = 169 cells, normal 6 s each: 10 + 4 * 6 = 34
    assert solve_seconds("normal", 4, 13, settings.timer) == pytest.approx(34.0)
    assert solve_seconds("normal", 1, 12, settings.timer) == settings.timer.min_s
    assert solve_seconds("hard", 40, 17, settings.timer) == settings.timer.max_s


def test_plan_rejects_a_target_with_no_placement(book, settings):
    grid = book.puzzles[0].grids[1]
    with pytest.raises(ValueError, match="no placement"):
        plan_round(
            grid,
            ["NOTAWORD"],
            "normal",
            title="t",
            subtitle="s",
            pacing=settings.pacing,
            timer=settings.timer,
        )


def test_still_round_rejects_bad_level_puzzle_and_grid(book, settings):
    for position, grid_id, level in ((1, None, "nope"), (99, None, "normal"), (1, "x", "normal")):
        with pytest.raises(PackError):
            plan_still_round(book, position, grid_id, level, 3, settings)


def test_phases_run_in_order_and_timer_counts_down(book, settings):
    plan = _plan(book, settings)
    assert _state(plan, settings, 0).phase == "establish"
    solving = _state(plan, settings, plan.establish_s + 1)
    assert solving.phase == "solve"
    assert solving.timer_remaining_s == pytest.approx(plan.solve_s - 1)
    assert _state(plan, settings, plan.reveal_start_s + 0.1).phase == "reveal"
    last = _state(plan, settings, plan.duration_s - 0.1)
    assert last.phase == "recap"
    assert last.timer_remaining_s == 0


def test_reveals_cover_exactly_the_cells_that_spell_the_word(book, settings):
    plan = _plan(book, settings)
    state = _state(plan, settings, plan.duration_s - 0.1)
    assert [placement.word for placement, _ in state.sweeps] == [p.word for p in plan.targets]
    assert all(progress == 1.0 for _, progress in state.sweeps)
    for placement, _ in state.sweeps:
        assert plan.grid.spelled_by(placement) == placement.word
        assert len(placement.cells()) == len(placement.word)


def _poses(plan, settings, start, length):
    return {_state(plan, settings, start + length * i / 10).camera for i in range(10)}


def test_camera_moves_in_every_phase_when_the_drift_is_on(book, settings):
    drifting = replace(settings, camera=replace(settings.camera, drift_amplitude_px=6.0))
    plan = _plan(book, drifting)
    windows = (
        (0, plan.establish_s),
        (plan.establish_s, plan.solve_s),
        (plan.reveal_start_s, plan.duration_s - plan.reveal_start_s),
    )
    for start, length in windows:
        assert len(_poses(plan, drifting, start, length)) > 1


def test_camera_holds_still_after_the_push_in_when_the_drift_is_off(book, settings):
    # ADR 0008: the motion then comes from the timer and the reveals, not from the camera.
    still = replace(settings, camera=replace(settings.camera, drift_amplitude_px=0.0))
    plan = _plan(book, still)
    assert len(_poses(plan, still, 0, plan.establish_s)) > 1
    assert len(_poses(plan, still, plan.establish_s, plan.solve_s)) == 1
    assert len(_poses(plan, still, plan.reveal_start_s, plan.duration_s - plan.reveal_start_s)) == 1


def test_layout_fits_the_safe_zone_and_a_bad_box_is_caught(settings):
    layout = build_layout(settings)
    assert safe_zone_violations(layout.boxes(), settings) == []
    stray = {"badge": Rect(1700, 900, 200, 100)}
    assert len(safe_zone_violations(stray, settings)) == 2  # outside, and in a keep-clear box
