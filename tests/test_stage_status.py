"""Stage status: done, stale or missing, judged from file times."""

import os
from pathlib import Path

from factory.application.stage_status import stage_status
from factory.domain.stages import StageState
from factory.infrastructure.stage_files import RepositoryStageFiles

SLUG = "demo"


def _touch(root: Path, relative: str, when: int) -> None:
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("x", encoding="utf-8")
    os.utime(path, (when, when))


def _states(root: Path) -> dict[str, StageState]:
    results = stage_status(SLUG, RepositoryStageFiles(root))
    return {item.name: item.state for item in results}


def test_a_new_book_has_every_stage_missing(tmp_path: Path):
    assert set(_states(tmp_path).values()) == {StageState.MISSING}


def test_files_in_order_are_done(tmp_path: Path):
    _touch(tmp_path, "book/designs/demo/cover.toml", 10)
    _touch(tmp_path, "book/out/demo/interior.pdf", 20)
    _touch(tmp_path, "book/out/demo/video_pack.json", 30)
    states = _states(tmp_path)
    assert [states[name] for name in ("design", "build", "pack")] == [StageState.DONE] * 3
    assert states["import"] is StageState.MISSING


def test_a_newer_design_makes_the_build_and_the_pack_stale(tmp_path: Path):
    _touch(tmp_path, "book/out/demo/interior.pdf", 20)
    _touch(tmp_path, "book/out/demo/video_pack.json", 30)
    _touch(tmp_path, "book/designs/demo/cover.toml", 40)
    states = _states(tmp_path)
    assert states["design"] is StageState.DONE
    assert states["build"] is StageState.STALE
    assert states["pack"] is StageState.STALE


def test_flow_filter_keeps_one_flow(tmp_path: Path):
    results = stage_status(SLUG, RepositoryStageFiles(tmp_path), "video")
    assert [item.name for item in results] == ["import", "render", "release"]
