"""Poses, the composer, posable rigs and the suspect kit (ADR 0040). Folders are in tmp_path."""

import hashlib
import json
import tomllib
from pathlib import Path

import pytest
from test_rig import PALETTE, PARTS, build_rig

from puzzlebook import video_status
from puzzlebook.case_notes import CaseNotes, render_notes
from puzzlebook.design import DesignError
from puzzlebook.design.kit import allowed_pairs, load_kit, suspect, suspect_asset
from puzzlebook.design.pose import (
    Piece,
    compose,
    load_expressions,
    load_poses,
    map_path,
    sheet_html,
)
from puzzlebook.design.rig import LIMB_PARTS, POSABLE_SWAPS, load_rig, rig_asset
from puzzlebook.video_pack import _case_file_number, suspect_figures
from puzzlebook.video_pack_checks import _characters_problems


def posable_parts() -> dict:
    parts = dict(PARTS)
    for name in LIMB_PARTS:
        parts[name] = ("torso", 10, None, True, (50, 110))
    for group, names in POSABLE_SWAPS.items():
        parent = {"hand_left": "forearm_left", "hand_right": "forearm_right"}.get(group, "head")
        for index, name in enumerate(names):
            parts[name] = (parent, 60, group, index == 0, (50, 40))
    return parts


def _piece(d: str, pivot=(0, 0), parent=None, z=0) -> Piece:
    return Piece(pivot, parent, z, None, True, ((d, "#000000"),))


def test_a_turn_rotates_about_the_pivot_and_carries_the_child():
    parts = {
        "arm": _piece("M10 0L20 0Z", pivot=(0, 0)),
        "hand": _piece("M20 0Z", pivot=(20, 0), parent="arm", z=1),
    }
    assert compose(parts) == [("M10 0L20 0Z", "#000000"), ("M20 0Z", "#000000")]
    turned = compose(parts, {"arm": 90})
    assert [d for d, _ in turned] == ["M0 10L0 20Z", "M0 20Z"]
    # The hand turns about its own pivot first, then goes where the arm takes it.
    assert compose(parts, {"arm": 90, "hand": 180})[1][0] == "M0 20Z"
    assert compose(parts, {"arm": 90}) == turned
    # A part brought to the front is drawn last, with its children.
    parts["body"] = _piece("M1 1Z", z=5)
    assert compose(parts, front=("arm",))[0][0] == "M1 1Z"


def test_a_short_number_form_keeps_its_value_and_sign():
    assert map_path("M.5 -.5L5. 1Z", lambda across, down: (across, down)) == "M0.5 -0.5L5 1Z"


def test_a_part_tree_with_a_cycle_or_an_unknown_parent_is_refused(tmp_path):
    for parent in ("forearm_left", "torse"):
        parts = posable_parts()
        parts["arm_left"] = (parent, *parts["arm_left"][1:])
        with pytest.raises(DesignError, match="do not lead to a root"):
            load_rig("test-figure", build_rig(tmp_path / parent, parts), PALETTE)


@pytest.mark.parametrize(
    "skin",
    [
        'kit-one = ["#F8BE9C"]\n',
        'kit-one = ["#F8BE9C"]\nkit-too = ["#F8BE9C"]\n',
        'kit-one = ["#F8BE9C"]\nkit-two = ["F8BE9C"]\n',
        'kit-one = ["#F8BE9C"]\nkit-two = ["#F8BE9C", "#84290A"]\n',
    ],
)
def test_a_wrong_skin_table_is_refused(tmp_path, skin):
    folder = build_kit(tmp_path)
    with (folder / "kit.toml").open("a", encoding="utf-8") as kit_file:
        kit_file.write("[skin]\n" + skin)
    with pytest.raises(DesignError, match="skin"):
        load_kit(folder)


@pytest.mark.parametrize("data", ["M0 0H5Z", "m0 0Z", "M0 0 L5Z", "M0 0 - L1 1Z"])
def test_a_path_the_composer_cannot_rotate_is_refused(data):
    with pytest.raises(DesignError):
        map_path(data, lambda x, y: (x, y))


def test_an_unknown_part_state_or_angle_is_refused():
    parts = {"arm": _piece("M0 0Z")}
    for turns, swaps in (({"leg": 5}, {}), ({"arm": 270}, {}), ({}, {"eyes": "arm"})):
        with pytest.raises(DesignError):
            compose(parts, turns, swaps)


def test_the_shipped_poses_and_expressions_work_on_a_posable_rig(tmp_path):
    rig = load_rig("test-figure", build_rig(tmp_path, posable_parts()), PALETTE)
    entry = rig_asset(rig)
    assert [pose["name"] for pose in entry["poses"]] == list(load_poses())
    assert len(entry["expressions"]) == len(load_expressions()) == 9
    assert _characters_problems([entry]) == []
    html = sheet_html(rig.pieces(), rig.spec.viewbox, load_poses(), load_expressions())
    assert html.count("<figure>") == 17 and "transform" not in html


def test_a_half_posable_rig_is_refused(tmp_path):
    parts = posable_parts()
    del parts["brows_sad"]
    with pytest.raises(DesignError, match="swap group brows"):
        load_rig("test-figure", build_rig(tmp_path, parts), PALETTE)


def test_a_pose_naming_a_missing_state_fails_the_pack_check(tmp_path):
    rig = load_rig("test-figure", build_rig(tmp_path, posable_parts()), PALETTE)
    entry = rig_asset(rig)
    entry["expressions"][0]["swaps"]["mouth"] = "mouth_missing"
    assert any("lacks" in problem for problem in _characters_problems([entry]))


def build_kit(
    root: Path, signer: str | None = "owner", groups: str = 'male = ["kit-one", "kit-two"]\n'
) -> Path:
    palette = 'palette = ["#84290A", "#F8BE9C"]\n'
    for rig_id in ("kit-one", "kit-two"):
        rigs = build_rig(root / "build", posable_parts(), rig_id, palette)
    folder = rigs
    (folder / "kit.toml").write_text(
        'figures = ["kit-one", "kit-two"]\n'
        f"[groups]\n{groups}"
        '[colours.blue]\nkit-one = { "#84290A" = "#112233" }\n'
        '[greys]\n"#84290A" = "#595959"\n"#F8BE9C" = "#C7C7C7"\n"#112233" = "#949494"\n',
        encoding="utf-8",
    )
    (folder / "kit-sheet.png").write_bytes(b"sheet")
    full = {name: folder / name / "character_full.svg" for name in ("kit-one", "kit-two")}
    digests = {name: hashlib.sha256(path.read_bytes()).hexdigest() for name, path in full.items()}
    hashes = chr(10).join(f'{name} = "{digest}"' for name, digest in digests.items())
    record = (
        f'[sheet]\nfile = "kit-sheet.png"\nsha256 = "{hashlib.sha256(b"sheet").hexdigest()}"\n'
        f"[sheet.figures]\n{hashes}\n"
        f"[sheet.groups]\n{groups}"
    )
    if signer:
        record += (
            f'[sheet.likeness]\nchecked_on = 2026-12-07\nchecked_by = "{signer}"\n'
            'compared_with = "invented"\nresult = "unlike"\n'
        )
    (folder / "LICENCES.toml").write_text(record, encoding="utf-8")
    return folder


def test_a_suspect_takes_the_head_of_one_figure_and_the_body_of_another(tmp_path):
    kit = load_kit(build_kit(tmp_path))
    chosen = suspect(kit, "kit-one", "kit-two", "blue")
    assert chosen.sources["head"] == "kit-two" and chosen.sources["torso"] == "kit-one"
    assert chosen.pieces["torso"].paths[0][1] == "#112233"
    assert chosen.pieces["head"].paths[0][1] == "#84290A"  # a head keeps its colours
    entry = suspect_asset(kit, 2, "Stage Manager", chosen)
    assert _characters_problems([entry]) == []
    torso = next(part for part in entry["parts"] if part["part"] == "torso")
    assert torso["recolour"] and torso["path"].startswith("assets/rigs/kit/kit-one/")
    for body, head, colour in (("kit-nine", "kit-one", ""), ("kit-one", "kit-one", "green")):
        with pytest.raises(DesignError):
            suspect(kit, body, head, colour)


@pytest.mark.parametrize("signer", ["claude", None])
def test_the_kit_sheet_needs_the_owners_record(tmp_path, signer):
    with pytest.raises(DesignError, match="owner"):
        load_kit(build_kit(tmp_path, signer))


def test_a_changed_figure_no_longer_matches_the_signed_sheet(tmp_path):
    folder = build_kit(tmp_path)
    (folder / "LICENCES.toml").write_text(
        (folder / "LICENCES.toml")
        .read_text(encoding="utf-8")
        .replace('kit-two = "', 'kit-two = "0'),
        encoding="utf-8",
    )
    with pytest.raises(DesignError, match="current figures"):
        load_kit(folder)


APART = 'male = ["kit-one"]\nfemale = ["kit-two"]\n'


def test_a_head_and_body_of_different_groups_are_refused(tmp_path):
    kit = load_kit(build_kit(tmp_path, groups=APART))
    assert allowed_pairs(kit.spec) == [("kit-one", "kit-one"), ("kit-two", "kit-two")]
    with pytest.raises(DesignError, match="different groups"):
        suspect(kit, "kit-one", "kit-two")
    chosen = {"body": "kit-one", "head": "kit-two"}
    with pytest.raises(DesignError, match="different groups"):
        suspect_figures(
            _notes(suspects=[chosen, chosen]), build_kit(tmp_path / "pack", groups=APART)
        )


@pytest.mark.parametrize(
    "groups",
    [
        'male = ["kit-one"]\n',
        'male = ["kit-one", "kit-two"]\nfemale = ["kit-two"]\n',
        'male = ["kit-one", "kit-two", "kit-nine"]\n',
        'tall = ["kit-one", "kit-two"]\n',
    ],
)
def test_each_figure_is_in_exactly_one_known_group(tmp_path, groups):
    with pytest.raises(DesignError, match="groups"):
        load_kit(build_kit(tmp_path, groups=groups))


def test_a_changed_group_no_longer_matches_the_signed_sheet(tmp_path):
    folder = build_kit(tmp_path, groups=APART)
    spec = (folder / "kit.toml").read_text(encoding="utf-8")
    together = spec.replace(APART, 'male = ["kit-one", "kit-two"]\n')
    assert together != spec
    (folder / "kit.toml").write_text(together, encoding="utf-8")
    with pytest.raises(DesignError, match="current groups"):
        load_kit(folder)


def _notes(**figure) -> CaseNotes:
    text = render_notes(1, {"suspects": ["Cook", "Usher"], "port": "x"})
    notes = CaseNotes.model_validate(tomllib.loads(text))
    for suspect_notes, values in zip(notes.suspect, figure.get("suspects", []), strict=False):
        for key, value in values.items():
            setattr(suspect_notes, key, value)
    return notes


def test_suspect_figures_come_from_the_notes_for_all_or_none(tmp_path):
    folder = build_kit(tmp_path)
    assert suspect_figures(_notes(), folder) == []
    chosen = {"body": "kit-one", "head": "kit-two"}
    entries = suspect_figures(_notes(suspects=[chosen, chosen]), folder)
    assert [entry["name"] for entry, _ in entries] == ["Cook", "Usher"]
    with pytest.raises(ValueError, match="Usher"):
        suspect_figures(_notes(suspects=[chosen]), folder)
    with pytest.raises(DesignError, match="not a kit figure"):
        suspect_figures(_notes(suspects=[chosen, {"body": "x", "head": "y"}]), folder)


def test_only_the_files_the_command_writes_belong_to_a_case():
    for name in ("case-002.json", "case-002.png", "case-002-suspect-1.png"):
        assert _case_file_number(name) == 2
    assert _case_file_number("case-002-auburn-curls.png") == 2
    for name in ("case-2.png", "case-002-thumbnail.png", "case-002-suspect-1.json"):
        assert _case_file_number(name) is None


def test_a_figure_that_no_longer_matches_its_files_makes_the_pack_stale(tmp_path, monkeypatch):
    kit = load_kit(build_kit(tmp_path))
    monkeypatch.setattr(video_status, "load_kit", lambda folder=None: kit)
    entry = suspect_asset(kit, 1, "Cook", suspect(kit, "kit-one", "kit-two", "blue"))
    recorded = json.loads(json.dumps(entry | {"sheet": {}}))
    assert video_status._figures_are_current([recorded], None)
    recorded["poses"][0]["turns"]["arm_left"] = 99
    assert not video_status._figures_are_current([recorded], None)


def test_the_kit_key_picks_the_period_kit_and_the_shown_paths_follow(tmp_path):
    folder = build_kit(tmp_path)
    chosen = {"body": "kit-one", "head": "kit-two"}
    notes = _notes(suspects=[chosen, chosen])
    modern = suspect_figures(notes, folder)[0][0]
    assert modern["parts"][0]["path"].startswith("assets/rigs/kit/")
    notes.kit = "kit-1893"
    entry = suspect_figures(notes, folder)[0][0]
    assert entry["parts"][0]["path"].startswith("assets/rigs/kit-1893/")
    assert "kit" not in notes.filled()  # it says where to read, and the pack takes no new key
    with pytest.raises(ValueError, match="kit"):
        CaseNotes.model_validate({"suspect": [], "kit": "kit-1920"})
