from pathlib import Path

from kdp_longform.adapters.ffmpeg_commands import cut_scene_args
from kdp_longform.application.scenes import scenes_of
from kdp_longform.domain.episode_plan import Chapter, EpisodePlan, SegmentSpec
from kdp_longform.infrastructure.scene_files import clear_scenes

PLAN = EpisodePlan(
    (SegmentSpec(0, "bumper", 90, "a"), SegmentSpec(1, "bumper", 60, "b")),
    (Chapter(0.0, "Opening"), Chapter(3.0, "Who did it?")),
    30,
)


def test_scenes_cover_the_video_with_no_gap():
    first, second = scenes_of(PLAN)
    assert (first.first_frame, first.frames, first.file_name) == (0, 90, "01-opening.mp4")
    assert (second.first_frame, second.frames, second.file_name) == (90, 60, "02-who-did-it.mp4")
    assert not first.holds(3.0) and second.holds(3.0)


def test_a_cut_seeks_half_a_frame_early_and_keeps_the_frame_count(settings):
    command = cut_scene_args(
        settings.stage, settings.render, Path("video.mp4"), Path("02.mp4"), 90, 60
    )
    fps = settings.stage.fps
    assert command[command.index("-ss") + 1] == f"{89.5 / fps:.6f}"
    assert command[command.index("-frames:v") + 1] == "60"
    assert command.index("-ss") < command.index("-i")


def test_clearing_keeps_a_file_that_the_tool_did_not_write(tmp_path):
    for name in ("01-opening.mp4", "scenes.md", "my notes.txt", "keep.mp4"):
        (tmp_path / name).write_text("x", encoding="utf-8")
    clear_scenes(tmp_path)
    assert sorted(path.name for path in tmp_path.iterdir()) == ["keep.mp4", "my notes.txt"]
