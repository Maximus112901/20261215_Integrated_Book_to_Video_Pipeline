"""Format 4: suspects, poses, expressions and sprite sheets (ADR 0018). The fixtures are the
factory's own. All other files are made here."""

import hashlib
import json
from pathlib import Path

import pytest
from pack_contract.book import AssetRef
from pack_contract.book_files import parse_book_files
from pack_contract.character import Character, CharacterPart, RigExpression, RigPose
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.domain.art import CharacterRig
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.figure import figure_parts, framed_viewbox
from kdp_longform.infrastructure import case_files
from kdp_longform.infrastructure.art_licences import (
    ArtLicenceError,
    ArtLicences,
    load_art_approvals,
)
from kdp_longform.infrastructure.figure_composer import figure_svg, read_paths

FOLDER = PACKS
SMALL = FOLDER / "small_v4.video_pack.json"
STORY = FOLDER / "story_v4.video_pack.json"
PINNED_SHA256 = {
    SMALL: "734e67d8d9a9f27ca7876ce5542f6de2216f5046c1777db1a52240cdcec34f47",
    STORY: "2b4674ca1da071b79e5f10a968eca90a2e9daa5a5ed05ec5d69c37b011a8743e",
}
SIZES = frozenset({10, 12, 13, 15, 17})


def story_data():
    return json.loads(STORY.read_text(encoding="utf-8"))


def parse(data):
    return parse_pack(json.dumps(data), video_grid_sizes=SIZES)


def suspect_of(data):
    return next(item for item in data["assets"]["characters"] if item["role"] == "suspect")


@pytest.mark.parametrize("path", PINNED_SHA256, ids=lambda path: path.name)
def test_sample_file_is_unchanged_and_parses(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PINNED_SHA256[path]
    assert parse_pack(path.read_text(encoding="utf-8"), video_grid_sizes=SIZES).format_version == 4


def test_figures_notes_and_sheets_are_read():
    book = parse(story_data())
    assert book.detective.full_path
    [suspect] = book.suspects_of(1)
    assert suspect.full_path == ""
    assert suspect.pose("point").turns == (("arm_left", -55.0),)
    assert dict(suspect.expression("neutral").swaps)["eyes"] == "eyes_open"
    assert any(part.recolour == (("#84290A", "#112233"),) for part in suspect.parts)
    assert [sheet.path.rsplit("/", 1)[1] for sheet in book.sheets] == ["case-001-suspect-1.png"]
    assert book.story.mystery(1).notes.setting == "Elm Village"
    # The factory's fixture names a suspect that its story lacks. It is kept and warned about.
    assert any("'Cook' is not a suspect" in warning for warning in book.warnings)


@pytest.mark.parametrize(
    ("change", "where"),
    [
        (lambda s: s.pop("role"), "role"),
        (lambda s: s.update(role="victim"), "role"),
        (lambda s: s["poses"][0]["turns"].update(tail=5), "turns.tail"),
        (lambda s: s["poses"][0]["turns"].update(arm_left="up"), "turns.arm_left"),
        (lambda s: s["poses"][0].update(front=["tail"]), "front"),
        (lambda s: s["poses"][0]["swaps"].update(hand_left="torso"), "swaps.hand_left"),
        (lambda s: s["expressions"][0]["swaps"].update(ears="eyes_open"), "swaps.ears"),
        (lambda s: s["poses"].append(dict(s["poses"][0])), "poses"),
        (lambda s: s["parts"][0].update(recolour={"red": "#112233"}), "recolour"),
        (lambda s: s["parts"][0].update(recolour={"#84290A": "url(x)"}), "recolour"),
        (lambda s: s["parts"][0].update(recolour={"#84290a": "#1", "#84290A": "#2"}), "recolour"),
        (lambda s: s["sheet"].update(path="../sheet.png"), "sheet.path"),
    ],
)
def test_a_bad_figure_is_rejected(change, where):
    data = story_data()
    change(suspect_of(data))
    with pytest.raises(PackError, match=where):
        parse(data)


def case_data(number):
    """The fixture's case moved to another mystery number, with its own suspect sheet."""
    data = story_data()
    offset = (number - 1) * len(data["puzzles"])
    for puzzle in data["puzzles"]:
        old = puzzle["position"]
        puzzle["position"] = old + offset
        puzzle["mystery"] = number
        for grid in puzzle["grids"]:
            grid["grid_id"] = grid["grid_id"].replace(f"p{old}-", f"p{old + offset}-", 1)
    for chapter in data["case"]["chapters"]:
        if chapter["kind"] == "puzzle":
            chapter["puzzle"] += offset
    data["story"]["cases"][0]["position"] = number
    data["case"].update(number=number, book_only_remaining=0)
    for entry in data["assets"]["case_art"]:
        entry["mystery"] = number
    suspect_of(data)["sheet"]["path"] = f"out/story_fixture/video_pack/case-{number:03}-s.png"
    return data


def load(*packs):
    files = {f"video_pack/case-{i:03}.json": json.dumps(data) for i, data in enumerate(packs, 1)}
    return parse_book_files(files, video_grid_sizes=SIZES)


def test_each_case_keeps_its_own_suspects_and_one_detective():
    second = case_data(2)
    suspect_of(second)["name"] = "Another"
    book = load(case_data(1), second)
    assert [item.role for item in book.characters] == ["detective", "suspect", "suspect"]
    assert [item.name for item in book.suspects_of(2)] == ["Another"]
    assert len(book.sheets) == 2


def test_a_different_detective_is_rejected():
    second = case_data(2)
    second["assets"]["characters"][0]["viewbox"] = [0, 0, 101, 150]
    with pytest.raises(PackError, match="detective differs"):
        load(case_data(1), second)


# ----- drawing order and composing --------------------------------------------------------------


def part(name, parent, z, swap=None, rest=True, recolour=(), path=""):
    return CharacterPart(
        name, parent, path or f"{name}.svg", "0" * 64, "L.toml", (5, 5), z, rest, swap, recolour
    )


def figure(*parts, front=(), turns=()):
    return Character(
        "suspect-1",
        "Cook",
        "case",
        (0, 0, 80, 120),
        "",
        "",
        "",
        parts,
        "suspect",
        1,
        (RigPose("stand", turns, (), front),),
        (RigExpression("neutral", (("eyes", "eyes_shut"),)),),
    )


PARTS = (
    part("torso", None, 20),
    part("arm", "torso", 5),
    part("hand", "arm", 6),
    part("eyes_open", "torso", 50, "eyes"),
    part("eyes_shut", "torso", 50, "eyes", rest=False),
)


def test_parts_draw_by_z_and_the_face_names_the_swap():
    drawn = [item.part.name for item in figure_parts(figure(*PARTS), "stand", "neutral")]
    assert drawn == ["arm", "hand", "torso", "eyes_shut"]


def test_front_parts_and_their_children_draw_above_all():
    character = figure(*PARTS, front=("arm",))
    drawn = [item.part.name for item in figure_parts(character, "stand", "neutral")]
    assert drawn == ["torso", "eyes_shut", "arm", "hand"]


def test_a_child_follows_its_parents_turn():
    character = figure(*PARTS, turns=(("arm", 90.0),))
    matrices = {i.part.name: i.matrix for i in figure_parts(character, "stand", "neutral")}
    assert matrices["hand"] == pytest.approx(matrices["arm"])
    # Clockwise on screen about (5, 5): the point right of the pivot moves below it.
    a, b, c, d, e, f = matrices["arm"]
    assert (a * 6 + c * 5 + e, b * 6 + d * 5 + f) == pytest.approx((5, 6))


def test_the_frame_leaves_an_eighth_of_the_width_on_each_side():
    assert framed_viewbox(figure(*PARTS)) == (-10, 0, 100, 120)


def svg(body):
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 80 120">{body}</svg>'.encode()


def test_recolour_ignores_letter_case(tmp_path):
    (tmp_path / "torso.svg").write_bytes(svg('<path d="M0 0 L9 0 L9 9 Z" fill="#aabbcc"/>'))
    character = figure(part("torso", None, 1, recolour=(("#AABBCC", "#112233"),)))
    character = Character(**{**character.__dict__, "expressions": (RigExpression("neutral", ()),)})
    drawn = figure_svg(CharacterRig(character, str(tmp_path)), "stand", "neutral").decode()
    assert 'fill="#112233"' in drawn
    assert "AABBCC" not in drawn.upper()


@pytest.mark.parametrize(
    "source",
    [
        svg('<path d="M0 0 C1 1 2 2 3 3" fill="#000000"/>'),
        svg('<path d="M0 0 L1 1" fill="url(#a)"/>'),
        svg('<path d="M0 0 L1 1" fill="#000000" onload="x"/>'),
        svg('<image href="x.png"/>'),
        b"<!DOCTYPE svg>" + svg(""),
        b"not xml",
    ],
)
def test_only_plain_paths_are_drawn(source):
    with pytest.raises(PlanError):
        read_paths(source, "part.svg")


# ----- licence gate -----------------------------------------------------------------------------

KIT_ENTRY = """
[[asset]]
file = "character_full.svg"
commercial_use = true
video_use = true
[asset.likeness]
checked_by = "{checked_by}"
result = "unlike"

[[asset]]
file = "torso.svg"
commercial_use = true
video_use = {video_use}
likeness_of = "{likeness_of}"
"""


def kit_book(tmp_path, **change):
    values = {"checked_by": "owner", "video_use": "true", "likeness_of": "character_full.svg"}
    kit = tmp_path / "kit"
    kit.mkdir()
    (kit / "torso.svg").write_bytes(b"shape")
    (kit / "LICENCES.toml").write_text(KIT_ENTRY.format(**values | change), encoding="utf-8")
    sha = hashlib.sha256(b"shape").hexdigest()
    torso = CharacterPart(
        "torso", None, "kit/torso.svg", sha, "kit/LICENCES.toml", (0, 0), 1, True, None
    )
    return Character("suspect-1", "Cook", "case", (0, 0, 1, 1), "", "", "", (torso,), "suspect")


def test_a_kit_part_is_cleared_by_the_owners_record_it_points_at(tmp_path):
    suspect = kit_book(tmp_path)
    assert list(ArtLicences(tmp_path).check_character(suspect)) == ["torso"]


@pytest.mark.parametrize(
    "change",
    [{"checked_by": "claude"}, {"video_use": "false"}, {"likeness_of": "other.svg"}],
)
def test_a_kit_part_without_clearance_is_refused(tmp_path, change):
    suspect = kit_book(tmp_path, **change)
    with pytest.raises(ArtLicenceError):
        ArtLicences(tmp_path).check_character(suspect)


def scene(tmp_path, extra=""):
    (tmp_path / "art").mkdir()
    (tmp_path / "art" / "scene.svg").write_bytes(b"scene")
    record = f'[[asset]]\nfile = "scene.svg"\ncommercial_use = true\n{extra}'
    (tmp_path / "art" / "LICENCES.toml").write_text(record, encoding="utf-8")
    sha = hashlib.sha256(b"scene").hexdigest()
    return AssetRef("case_art[0]", "art/scene.svg", sha, "art/LICENCES.toml", 1)


def approvals(tmp_path, asset, sha=None):
    path = tmp_path / "art-approvals.toml"
    text = f'[[approval]]\npath = "{asset.path}"\nsha256 = "{sha or asset.sha256}"\n'
    path.write_text(text, encoding="utf-8")
    return load_art_approvals(path)


def test_a_scene_without_video_use_needs_the_owners_approval(tmp_path):
    asset = scene(tmp_path)
    with pytest.raises(ArtLicenceError, match="video"):
        ArtLicences(tmp_path).check_case_video(asset)
    assert ArtLicences(tmp_path, approvals(tmp_path, asset)).check_case_video(asset)


def test_an_approval_of_other_bytes_does_not_count(tmp_path):
    asset = scene(tmp_path)
    other = approvals(tmp_path, asset, sha="0" * 64)
    with pytest.raises(ArtLicenceError, match="video"):
        ArtLicences(tmp_path, other).check_case_video(asset)


def test_an_approval_never_overrides_a_refusal(tmp_path):
    asset = scene(tmp_path, "video_use = false\n")
    with pytest.raises(ArtLicenceError, match="video"):
        ArtLicences(tmp_path, approvals(tmp_path, asset)).check_case_video(asset)


def test_the_stored_approvals_name_the_two_scenes_and_the_plates_only():
    stored = load_art_approvals(Path(__file__).parents[1] / "config" / "art-approvals.toml")
    plates = [  # the owner approved these on 2026-12-19 (batch plates-001)
        f"{room}-{angle}.png"
        for room in ("dressing_room", "great_hall", "music_room")
        for angle in ("close", "medium", "wide")
    ] + ["wintermere_exterior-medium.png", "wintermere_exterior-wide.png"]
    assert sorted(path.rsplit("/", 1)[1] for path, _ in stored) == sorted(
        [*plates, "scene-1.svg", "scene-2.svg"]
    )


# ----- equal treatment of suspects --------------------------------------------------------------


def test_every_suspect_card_gets_the_same_poses_faces_and_window(tmp_path, monkeypatch):
    calls: dict[str, list] = {}

    def draw(rig, pose, expression, height, **motion):
        calls.setdefault(rig.character.name, []).append((pose, expression, height, motion))
        return rig.character.name

    class Card:
        def __init__(self, window):
            self.window = window

        def save(self, target):
            Path(target).write_text(repr(self.window), encoding="utf-8")

    monkeypatch.setattr(case_files.figure_composer, "draw_figure", draw)
    monkeypatch.setattr(
        case_files.portraits, "figure_portrait", lambda palette, posed, *window: Card(window)
    )

    class Mystery:
        number = 1
        suspects = ("Cook", "Baker")

    rigs = [
        CharacterRig(Character(name, name, "case", (0, 0, 1, 1), "", "", "", (), "suspect", 1), "")
        for name in Mystery.suspects
    ]
    cards = case_files._suspect_cards(tmp_path, None, Mystery, rigs, (0.1, 0.3), 6.0)
    assert calls["Cook"] == calls["Baker"]
    assert {pose for pose, _face, _height, _motion in calls["Cook"]} == {"stand"}
    assert {face for _pose, face, _height, _motion in calls["Cook"]} == {"neutral", "happy"}
    assert sorted(cards["Cook"]) == sorted(cards["Baker"])
    windows = {
        Path(path).read_text(encoding="utf-8")
        for states in cards.values()
        for path in states.values()
    }
    assert windows == {"(0.1, 0.3)"}
    with pytest.raises(PlanError, match="Baker"):
        case_files._suspect_cards(tmp_path, None, Mystery, rigs[:1], (0.1, 0.3), 6.0)
