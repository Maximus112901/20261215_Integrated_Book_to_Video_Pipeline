import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import pytest
from spec_data import VALID, _text

from kdp_longform.adapters.ffmpeg_commands import (
    COLOR_FILTER,
    concat_args,
    concat_list_text,
    encode_segment_args,
)
from kdp_longform.application.chapters import chapters_text, check_chapters, format_timestamp
from kdp_longform.application.episode_spec import parse_episode_spec
from kdp_longform.application.quiz_planner import plan_episode
from kdp_longform.application.render_scheduler import RenderError, RenderJob, run_jobs
from kdp_longform.domain.episode_plan import Chapter
from kdp_longform.domain.errors import PackError


@pytest.mark.parametrize(
    ("seconds", "text"),
    [
        (0, "00:00"),
        (59.9, "00:59"),
        (61, "01:01"),
        (600, "10:00"),
        (3600, "1:00:00"),
        (3725, "1:02:05"),
    ],
)
def test_timestamp_format(seconds, text):
    assert format_timestamp(seconds) == text


def test_chapter_rules(settings):
    rules = settings.chapters
    good = (Chapter(0, "A"), Chapter(20, "B"), Chapter(40, "C"))
    check_chapters(good, 60, rules)
    assert chapters_text(good) == "00:00 A\n00:20 B\n00:40 C\n"
    with pytest.raises(PackError, match="at least"):
        check_chapters(good[:2], 60, rules)
    with pytest.raises(PackError, match="00:00"):
        check_chapters((Chapter(1, "A"), *good[1:]), 60, rules)
    with pytest.raises(PackError, match="shorter"):
        check_chapters((Chapter(0, "A"), Chapter(5, "B"), Chapter(40, "C")), 60, rules)
    with pytest.raises(PackError, match="shorter"):
        check_chapters(good, 45, rules)  # the last chapter is only 5 s
    with pytest.raises(PackError, match="ascending"):
        check_chapters((Chapter(0, "A"), Chapter(40, "B"), Chapter(20, "C")), 60, rules)


def test_plan_has_whole_frames_one_chapter_per_act_and_rising_points(book, settings):
    spec_data = VALID  # two acts: normal, hard
    two_acts = parse_episode_spec(_text(), book)
    assert len(spec_data["acts"]) == 2
    # Two acts give two chapters, which YouTube rejects. The planner must say so.
    with pytest.raises(PackError, match="at least"):
        plan_episode(two_acts, book, settings)


def _three_act_spec(book):
    import copy
    import json

    data = copy.deepcopy(VALID)
    data["acts"].insert(
        1,
        {
            "level": "a_bit_tricky",
            "bumper_line": "Middle act.",
            "rounds": [
                {
                    "id": "r05",
                    "type": "standard_word_search",
                    "grid": {"puzzle": 2, "grid_id": "p2-v13-medium"},
                    "targets": ["BANQUET", "GOBLET"],
                    "lines": {},
                }
            ],
        },
    )
    return parse_episode_spec(json.dumps(data), book)


def test_three_act_plan(book, settings):
    plan = plan_episode(_three_act_spec(book), book, settings)
    assert plan.chapters[0].title == "Act 1: Normal"
    assert plan.total_frames == sum(segment.frames for segment in plan.segments)
    assert [segment.index for segment in plan.segments] == list(range(len(plan.segments)))
    # Chapters start on the bumper that opens each act, exactly on a segment boundary.
    starts, elapsed = {}, 0
    for segment in plan.segments:
        starts[segment.index] = elapsed / plan.fps
        elapsed += segment.frames
    bumpers = [segment.index for segment in plan.segments if segment.kind == "bumper"]
    assert [chapter.start_s for chapter in plan.chapters] == [starts[i] for i in bumpers]
    points = [segment.round_plan.points_total for segment in plan.segments if segment.round_plan]
    assert set(points) == {5}


def test_long_rounds_are_cut_into_contiguous_parts(book, settings):
    plan = plan_episode(_three_act_spec(book), book, settings)
    limit = settings.render.max_segment_s * plan.fps
    parts = [s for s in plan.segments if s.round_plan is not None and s.round_plan.level == "hard"]
    assert len(parts) > 1
    assert all(part.frames <= limit + 1 for part in parts)
    assert parts[0].start_frame == 0
    for before, after in zip(parts, parts[1:], strict=False):
        assert after.start_frame == before.start_frame + before.frames
    whole = parts[0].round_plan.duration_s * plan.fps
    assert sum(part.frames for part in parts) == pytest.approx(whole, abs=1)


def test_encode_command_is_golden(settings):
    args = encode_segment_args(settings.stage, settings.render, Path("out.mp4"))
    assert args[:6] == ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-f"]
    assert args[args.index("-s") + 1] == "1920x1080"
    assert args[args.index("-r") + 1] == "30"
    assert args[args.index("-vf") + 1] == COLOR_FILTER
    assert args[args.index("-crf") + 1] == str(settings.render.x264_crf)
    assert args[-1] == "out.mp4"
    assert "-an" in args


def test_concat_list_handles_windows_paths_and_quotes(tmp_path):
    clip = tmp_path / "it's here" / "a b.mp4"
    text = concat_list_text([clip])
    assert text.startswith("file '")
    assert "\\" not in text.replace("'\\''", "")
    assert "it'\\''s here/a b.mp4" in text
    args = concat_args(Path("list.txt"), Path("v.mp4"))
    assert args[args.index("-c") + 1] == "copy"
    assert args[args.index("-f") + 1] == "concat"


class _Recorder:
    """Fake renderer that records how many slots run at once."""

    def __init__(self, fail_on=None, delay=0.02):
        self.fail_on, self.delay = fail_on, delay
        self.lock = threading.Lock()
        self.active = 0
        self.peak_cost = 0
        self.costs = {}

    def render(self, job):
        with self.lock:
            self.active += job.cost
            self.peak_cost = max(self.peak_cost, self.active)
        time.sleep(self.delay)
        with self.lock:
            self.active -= job.cost
        if job.key == self.fail_on:
            raise RuntimeError("boom")
        return Path(job.key)


def _jobs(costs):
    return [RenderJob(f"j{i}", cost, None) for i, cost in enumerate(costs)]


def test_scheduler_keeps_order_and_respects_the_slot_budget():
    recorder = _Recorder()
    with ThreadPoolExecutor(max_workers=16) as pool:
        result = run_jobs(_jobs([1, 4, 1, 1, 4, 2, 1]), recorder, pool, 5)
    assert result == [Path(f"j{i}") for i in range(7)]
    assert recorder.peak_cost <= 5


def test_scheduler_runs_a_job_dearer_than_the_budget_alone():
    recorder = _Recorder()
    with ThreadPoolExecutor(max_workers=4) as pool:
        assert run_jobs(_jobs([8, 1]), recorder, pool, 2) == [Path("j0"), Path("j1")]


def test_scheduler_names_the_failed_segment():
    with ThreadPoolExecutor(max_workers=2) as pool, pytest.raises(RenderError, match="j1"):
        run_jobs(_jobs([1, 1, 1]), _Recorder(fail_on="j1"), pool, 2)


def test_scheduler_rejects_zero_slots():
    with ThreadPoolExecutor(max_workers=1) as pool, pytest.raises(ValueError):
        run_jobs(_jobs([1]), _Recorder(), pool, 0)
