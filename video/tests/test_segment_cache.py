from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from kdp_longform.domain.episode_plan import SegmentSpec
from kdp_longform.domain.narration import Line
from kdp_longform.infrastructure.segment_cache import Fingerprint, SegmentCache, Uncacheable


@dataclass(frozen=True)
class Renderer:
    badge_text: str
    art: str
    work_folder: Path


def _cache(tmp_path, renderer=None, tools=None):
    fonts = tmp_path / "fonts"
    fonts.mkdir(exist_ok=True)
    renderer = renderer or Renderer("From: A Book", "", tmp_path / "work")
    return SegmentCache(tmp_path / "cache", renderer, tools or {"ffmpeg": "7.1"}, fonts)


SEGMENT = SegmentSpec(3, "bumper", 60, "Hint 1", "Look at the clock.")


def test_key_ignores_the_index_and_the_work_folder(tmp_path):
    key = _cache(tmp_path).key(SEGMENT)
    moved = _cache(tmp_path, Renderer("From: A Book", "", tmp_path / "other"))
    assert moved.key(replace(SEGMENT, index=9)) == key


@pytest.mark.parametrize(
    "change",
    [{"text": "Look at the door."}, {"frames": 61}, {"start_frame": 1}, {"backdrop": 2}],
)
def test_key_changes_with_the_segment(tmp_path, change):
    cache = _cache(tmp_path)
    assert cache.key(replace(SEGMENT, **change)) != cache.key(SEGMENT)


def test_key_changes_with_settings_tools_and_fonts(tmp_path):
    key = _cache(tmp_path).key(SEGMENT)
    assert _cache(tmp_path, Renderer("From: B", "", tmp_path)).key(SEGMENT) != key
    assert _cache(tmp_path, tools={"ffmpeg": "7.2"}).key(SEGMENT) != key
    (tmp_path / "fonts" / "new.ttf").write_bytes(b"font")
    assert _cache(tmp_path).key(SEGMENT) != key


def test_key_changes_with_the_bytes_of_a_named_file(tmp_path):
    art = tmp_path / "scene.png"
    art.write_bytes(b"one")
    renderer = Renderer("badge", str(art), tmp_path)
    key = _cache(tmp_path, renderer).key(SEGMENT)
    art.write_bytes(b"two")  # same path, new picture
    assert _cache(tmp_path, renderer).key(SEGMENT) != key


def test_a_lines_speed_is_part_of_its_description():
    assert Fingerprint().describe(Line("Hello.", 1.2)) != Fingerprint().describe(Line("Hello."))


def test_a_value_that_cannot_be_described_is_refused():
    with pytest.raises(Uncacheable):
        Fingerprint().describe(object())


def test_fetch_returns_a_stored_clip_and_refuses_a_damaged_one(tmp_path):
    cache = _cache(tmp_path)
    clip, target = tmp_path / "clip.mp4", tmp_path / "target.mp4"
    clip.write_bytes(b"frames")
    assert not cache.fetch("abc", target)
    cache.store("abc", clip)
    assert cache.fetch("abc", target) and target.read_bytes() == b"frames"
    (tmp_path / "cache" / "abc.mp4").write_bytes(b"fram")  # cut short
    assert not cache.fetch("abc", target)
    assert not target.exists()
