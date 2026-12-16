from kdp_longform.application.scene_changes import (
    changed_scenes,
    manifest_text,
    scene_fingerprints,
    segment_scenes,
)
from kdp_longform.application.scenes import scenes_of
from kdp_longform.domain.episode_plan import Chapter, EpisodePlan, SegmentSpec
from kdp_longform.domain.narration import Cue

SEGMENTS = (SegmentSpec(0, "bumper", 90, "a"), SegmentSpec(1, "bumper", 60, "b"))
CHAPTERS = (Chapter(0.0, "Opening"), Chapter(3.0, "Hint 1"))


def _prints(line="Look at the clock.", keys=("one", "two"), audio="x", shared="s"):
    plan = EpisodePlan(SEGMENTS, CHAPTERS, 30, (Cue(3.5, line, 1.0),))
    return scene_fingerprints(plan, scenes_of(plan), keys, {line: audio}, shared)


def test_each_segment_has_its_scene():
    plan = EpisodePlan(SEGMENTS, CHAPTERS, 30)
    assert [scene.title for scene in segment_scenes(plan, scenes_of(plan))] == ["Opening", "Hint 1"]


def test_a_new_line_or_voice_changes_only_its_scene():
    old = manifest_text(_prints())
    assert changed_scenes(old, _prints()) == []
    assert changed_scenes(old, _prints(line="Look at the door.")) == [2]
    assert changed_scenes(old, _prints(audio="y")) == [2]
    assert changed_scenes(old, _prints(keys=("new", "two"))) == [1]
    assert changed_scenes(old, _prints(shared="new music")) == [1, 2]


def test_a_clip_with_no_key_counts_as_changed():
    old = manifest_text(_prints(keys=("", "two")))
    assert changed_scenes(old, _prints(keys=("", "two"))) == [1]


def test_an_unreadable_manifest_says_so():
    assert changed_scenes("", _prints()) is None
    assert changed_scenes('{"other": 1}', _prints()) is None
