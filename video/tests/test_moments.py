"""ADR 0011 D1: the `moments` block, the camera, the frames, the loop check and the plate gate."""

import json
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import pytest
from pack_contract.character import RigExpression, RigPose
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS
from PIL import Image, ImageChops
from test_story_reveal import _book_with_deductions

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.repetition_guard import (
    EarlierEpisode,
    RepetitionRules,
    repetition_findings,
)
from kdp_longform.domain.errors import PlanError
from kdp_longform.infrastructure.config import load_case_episode, load_case_profile
from kdp_longform.infrastructure.moment_files import load_moment_rules
from kdp_longform.infrastructure.moment_render import (
    LicensedPlates,
    frame_difference,
    loop_problem,
    render_moment_frame,
)
from kdp_longform.infrastructure.placeholder_plates import PlaceholderPlates

ROOT = Path(__file__).resolve().parents[1]
RULES = load_moment_rules(ROOT / "config" / "moments.toml")
SIZE = (320, 180)


@pytest.fixture(scope="module")
def book():
    """The reveal fixture's book with a detective that has two poses and two faces."""
    source = parse_pack(
        (PACKS / "story_v6.video_pack.json").read_text(encoding="utf-8"),
        video_grid_sizes=frozenset({12, 13, 15, 17}),
    )
    detective = replace(
        source.detective,
        poses=(RigPose("stand", (), (), ()), RigPose("point", (), (), ())),
        expressions=(RigExpression("neutral", ()), RigExpression("gasp", ())),
    )
    others = tuple(item for item in source.characters if item.role != "detective")
    return replace(_book_with_deductions(), characters=(detective, *others))


@pytest.fixture(scope="module")
def document(book, settings):
    profile = ROOT / "config" / "profiles" / "case_file.toml"
    screens = replace(
        load_case_episode(profile),
        spotlights_per_puzzle=0,
        odd_one_out_after_puzzles=(),
        leftover_guess_puzzles=(),
        coordinate_after_puzzles=(),
        who_did_it_s=0.0,
    )
    draft = draft_case_episode(
        book,
        1,
        load_case_profile(profile),
        screens,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="cozy_mystery",
    )
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
    return data


def _moment(book, **changes):
    detective = book.detective
    shot = {"plate": "galley-wide", "camera": "push", "seconds": 4.0, "transition": "cut"}
    moment = {
        "id": "m1",
        "beat": "discovery",
        "shots": [shot],
        "actors": [
            {
                "kind": "detective",
                "facing": "right",
                "scale": 1.0,
                "keyframes": [
                    {
                        "at": 0.0,
                        "x": 0.3,
                        "y": 0.9,
                        "pose": detective.poses[0].name,
                        "expression": detective.expressions[0].name,
                    },
                    {
                        "at": 4.0,
                        "x": 0.6,
                        "y": 0.9,
                        "pose": detective.poses[-1].name,
                        "expression": detective.expressions[-1].name,
                    },
                ],
            }
        ],
        "effects": [{"name": "dust", "intensity": 0.5}],
    }
    moment.update(changes)
    return moment


def _parse(book, document, moment):
    data = json.loads(json.dumps(document))
    data["moments"] = [moment]
    return parse_case_spec(json.dumps(data), book, moment_rules=RULES)


def test_a_good_moment_parses(book, document):
    spec = _parse(book, document, _moment(book))
    assert spec.moments[0].seconds == 4.0


@pytest.mark.parametrize(
    ("change", "match"),
    [
        ({"extra": 1}, "extra"),
        ({"beat": "party"}, "beat"),
        ({"effects": [{"name": "fire", "intensity": 0.5}]}, "name"),
        ({"effects": [{"name": "dust", "intensity": 5}]}, "intensity"),
        ({"props": ["a unicorn"]}, "not an item"),
        ({"narration_lines": ["nope"]}, "not in"),
        ({"loop": True, "shots": [None, None]}, "exactly one shot"),
    ],
)
def test_each_bad_moment_is_refused(book, document, change, match):
    moment = _moment(book)
    if change.get("shots") == [None, None]:
        change = dict(change, shots=[moment["shots"][0], dict(moment["shots"][0], camera="pull")])
    with pytest.raises(PackError, match=match):
        _parse(book, document, _moment(book, **change))


def test_bad_shots_and_actors_are_refused(book, document):
    for shot, match in (
        ({"plate": "galley"}, "plate"),
        ({"camera": "spin"}, "camera"),
        ({"seconds": 99}, "seconds"),
        ({"seconds": 0.5}, "seconds"),
        ({"transition": "dissolve"}, "last shot"),
    ):
        moment = _moment(book)
        moment["shots"] = [dict(moment["shots"][0], **shot)]
        with pytest.raises(PackError, match=match):
            _parse(book, document, moment)
    moment = _moment(book)
    moment["actors"][0]["keyframes"][0]["pose"] = "moonwalk"
    with pytest.raises(PackError, match="pose"):
        _parse(book, document, moment)


def test_unknown_key_in_moment_rules_file_is_refused(tmp_path):
    bad = tmp_path / "m.toml"
    bad.write_text("max_zoom = 1.5\n", encoding="utf-8")
    with pytest.raises(Exception, match="needs exactly"):
        load_moment_rules(bad)


def test_the_frames_show_a_camera_move_a_pose_change_and_are_repeatable(book, document):
    moment = _parse(book, document, _moment(book)).moments[0]
    plates = PlaceholderPlates()

    def frame(t):
        return render_moment_frame(moment, t, SIZE, plates, RULES, _coloured_actor)

    assert frame_difference(frame(0.0), frame(2.0)) > 1.0
    assert frame_difference(frame(2.0), frame(4.0)) > 1.0
    assert ImageChops.difference(frame(1.5), frame(1.5)).getbbox() is None


def _coloured_actor(actor, pose, expression, height):
    """A block whose colour follows the pose, so a pose change shows in the frames."""
    shade = sha256(f"{pose}{expression}".encode()).digest()
    return Image.new("RGBA", (max(2, height // 3), height), (shade[0], shade[1], shade[2], 255))


def test_a_loop_passes_only_when_its_ends_match(book, document):
    plates = PlaceholderPlates()
    moment = _moment(book, loop=True)
    moment["actors"] = []
    looped = _parse(book, document, moment).moments[0]
    assert loop_problem(looped, SIZE, plates, RULES) is None
    moment = _moment(book, loop=True)  # the actor ends elsewhere than it began
    broken = _parse(book, document, moment).moments[0]
    assert "differs" in loop_problem(broken, SIZE, plates, RULES, _coloured_actor)


def test_a_plate_with_no_licence_or_approval_is_refused(tmp_path):
    folder = tmp_path / "assets" / "plates"
    folder.mkdir(parents=True)
    picture = folder / "galley-wide.png"
    Image.new("RGB", (64, 36), (9, 9, 9)).save(picture)
    (folder / "LICENCES.toml").write_text("", encoding="utf-8")
    with pytest.raises(PlanError, match="no entry"):
        LicensedPlates(tmp_path).image("galley-wide")
    entry = (
        '[[file]]\npath = "galley-wide.png"\nlicence = "owner"\nsource = "Gemini"\n'
        'commercial_use = true\nvideo_use = false\naccessed = "2026-12-16"\n'
    )
    (folder / "LICENCES.toml").write_text(entry, encoding="utf-8")
    with pytest.raises(PlanError, match="not cleared"):
        LicensedPlates(tmp_path).image("galley-wide")
    (folder / "LICENCES.toml").write_text(entry.replace("video_use = false", "video_use = true"))
    with pytest.raises(PlanError, match="no owner approval"):
        LicensedPlates(tmp_path).image("galley-wide")
    digest = sha256(picture.read_bytes()).hexdigest()
    approved = frozenset({("assets/plates/galley-wide.png", digest)})
    assert LicensedPlates(tmp_path, approved).image("galley-wide").size == (64, 36)


def test_the_guard_warns_on_a_repeated_shot_pattern(book, document):
    spec = json.loads(json.dumps(document))
    spec["moments"] = [_moment(book)]
    other = json.loads(json.dumps(spec))
    other["moments"][0]["shots"][0]["plate"] = "library-wide"  # another room, same angle and move
    rules = RepetitionRules(min_words=4, lookback=3, still_tolerance_s=5.0)
    findings = repetition_findings(spec, [], [EarlierEpisode("a/b", other, ())], rules)
    assert any("moment shots" in finding for finding in findings)
