"""The companion dog rig and a book's video records (ADR 0042). Folders are made in tmp_path."""

import hashlib
from pathlib import Path
from types import SimpleNamespace

import pytest
from test_rig import PALETTE, build_rig

from puzzlebook import video_pack
from puzzlebook.design import DesignError, has_cover_design
from puzzlebook.design.rig import load_rig, rig_asset
from puzzlebook.design.video_art import approval_problem, load_background

DOG_ID = "test-dog"
MASTER = b"<svg>invented master</svg>"
# part: (parent, z, swap, rest, pivot)
DOG_RIG = {
    "body": (None, 20, None, True, (50, 100)),
    "head": ("body", 30, None, True, (30, 60)),
    "tail": ("body", 15, None, True, (70, 60)),
    "leg_front_far": ("body", 10, None, True, (30, 90)),
    "leg_front_near": ("body", 22, None, True, (40, 90)),
    "leg_back_far": ("body", 11, "hind_far", True, (60, 90)),
    "haunch_far": ("body", 12, "hind_far", False, (60, 90)),
    "leg_back_near": ("body", 23, "hind_near", True, (70, 90)),
    "haunch_near": ("body", 24, "hind_near", False, (70, 90)),
    "eyes_open": ("head", 31, "eyes", True, (30, 40)),
    "eyes_closed": ("head", 31, "eyes", False, (30, 40)),
}


def build_dog(root: Path) -> Path:
    extra = (
        f'kind = "dog"\nmaster_sha256 = "{hashlib.sha256(MASTER).hexdigest()}"\n'
        f"palette = {PALETTE}\n"
    )
    rigs = build_rig(root, DOG_RIG, DOG_ID, extra)
    folder = rigs / DOG_ID
    licences = folder / "LICENCES.toml"
    text = licences.read_text(encoding="utf-8")
    licences.write_text(text.replace('character = "', 'companion = "'), encoding="utf-8")
    (folder / "poses.toml").write_text(
        '[stand]\n\n[sit]\nturns = { body = 17 }\nhind_far = "haunch_far"\n', encoding="utf-8"
    )
    return rigs


def test_a_dog_rig_gives_a_companion_entry_with_poses_and_no_expressions(tmp_path):
    entry = rig_asset(load_rig(DOG_ID, build_dog(tmp_path)))
    assert entry["role"] == "companion" and "expressions" not in entry
    assert [pose["name"] for pose in entry["poses"]] == ["stand", "sit"]
    assert entry["poses"][1]["swaps"] == {"hind_far": "haunch_far", "hind_near": "leg_back_near"}


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ('checked_by = "owner"', 'checked_by = "claude"', "owner has signed"),
        ('companion = "test-dog"', 'character = "test-dog"', 'needs companion = "test-dog"'),
        ("video_use = true", "video_use = false", "video_use = false"),
    ],
)
def test_a_dog_rig_with_a_wrong_record_is_refused(tmp_path, old, new, expected):
    rigs = build_dog(tmp_path)
    licences = rigs / DOG_ID / "LICENCES.toml"
    text = licences.read_text(encoding="utf-8")
    licences.write_text(text.replace(old, new, 1), encoding="utf-8")
    with pytest.raises(DesignError, match=expected):
        load_rig(DOG_ID, rigs)


def test_a_rig_cut_from_another_master_does_not_fit_the_book(tmp_path, monkeypatch):
    rigs = build_dog(tmp_path)
    pack = SimpleNamespace(pack=SimpleNamespace(companion=SimpleNamespace(id=DOG_ID)))
    monkeypatch.setattr(video_pack, "load_pack", lambda _: pack)
    book = SimpleNamespace(story_pack="invented.v1", slug="invented")
    master = tmp_path.parent / "assets" / "books" / "invented" / "companion" / "master.svg"
    master.parent.mkdir(parents=True)
    master.write_bytes(MASTER)
    assert video_pack.companion_problem(book, tmp_path, rigs) is None
    master.write_bytes(b"<svg>another dog</svg>")
    assert "was not cut from" in video_pack.companion_problem(book, tmp_path, rigs)


SHA = "a" * 64
APPROVAL = (
    f'[[approval]]\npicture = "scene-1.svg"\nsha256 = "{SHA}"\nvideo_use = true\n'
    'video_use_basis = "invented"\napproved_by = "owner"\napproved_on = 2026-12-08\n'
)
LIKENESS = (
    '\n[asset.likeness]\nchecked_on = 2026-12-08\nchecked_by = "owner"\n'
    'compared_with = "invented"\nresult = "unlike"\n'
)
BACKGROUND = (
    '[[asset]]\nfile = "background-1.svg"\nsource = "invented"\nlicence = "model-traced"\n'
    'commercial_use = true\nvideo_use = true\nvideo_use_basis = "invented"\n'
    '\n[[asset.part]]\nname = "room"\nmodel = "FLUX.2 klein 4B fp8"\n'
    'model_licence = "Apache-2.0"\nseed = 1\nprompt = "invented"\nreference = "room.png"\n'
    'tracer = "invented"\nscope = "composition"\n' + LIKENESS
)


def video_records(root: Path, text: str, view_box: str | None = "0 0 1600 900") -> Path:
    folder = root.parent / "assets" / "books" / "invented" / "video"
    (folder / "reference").mkdir(parents=True)
    (folder / "reference" / "room.png").write_bytes(b"png")
    (folder / "LICENCES.toml").write_text(text, encoding="utf-8")
    if view_box:
        (folder / "background-1.svg").write_text(
            f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}">'
            '<path d="M0 0 L10 0 L10 10 Z" fill="#84290A"/></svg>',
            encoding="utf-8",
        )
    return folder


def test_an_approval_covers_only_the_bytes_the_owner_saw(tmp_path):
    folder = video_records(tmp_path, APPROVAL, view_box=None)
    assert approval_problem(folder, "scene-1.svg", SHA) is None
    assert "changed since" in approval_problem(folder, "scene-1.svg", "b" * 64)
    assert "no [[approval]]" in approval_problem(folder, "scene-2.svg", SHA)
    assert "no [[approval]]" in approval_problem(tmp_path / "none", "scene-1.svg", SHA)
    assert load_background(folder, 1) is None
    assert not has_cover_design(folder.parent)  # video records are no part of a cover


def test_an_approval_that_an_agent_signs_is_refused(tmp_path):
    text = APPROVAL.replace('approved_by = "owner"', 'approved_by = "claude"')
    with pytest.raises(DesignError, match="approved_by"):
        approval_problem(video_records(tmp_path, text, view_box=None), "scene-1.svg", SHA)


def test_a_signed_background_loads_with_its_hash(tmp_path):
    folder = video_records(tmp_path, BACKGROUND)
    file, digest = load_background(folder, 1)
    assert file.name == "background-1.svg"
    assert digest == hashlib.sha256(file.read_bytes()).hexdigest()


@pytest.mark.parametrize(
    ("text", "view_box", "expected"),
    [
        (BACKGROUND.replace(LIKENESS, ""), "0 0 1600 900", "likeness"),
        (BACKGROUND.replace('"owner"', '"claude"'), "0 0 1600 900", "only the owner"),
        (BACKGROUND.replace('scope = "composition"\n', ""), "0 0 1600 900", "scope"),
        (BACKGROUND.replace("video_use = true", "video_use = false"), "0 0 16 9", "video_use"),
        (BACKGROUND, "0 0 1200 900", "16:9"),
        (BACKGROUND, None, "needs both"),
        (APPROVAL, "0 0 1600 900", "needs both"),
    ],
)
def test_a_background_without_its_records_is_refused(tmp_path, text, view_box, expected):
    with pytest.raises(DesignError, match=expected):
        load_background(video_records(tmp_path, text, view_box), 1)


def test_a_misnamed_background_record_is_refused(tmp_path):
    text = BACKGROUND.replace("background-1.svg", "background-01.svg")
    with pytest.raises(DesignError, match="file"):
        load_background(video_records(tmp_path, text, view_box=None), 1)


def test_a_dog_rig_without_a_palette_says_so(tmp_path):
    rigs = build_dog(tmp_path)
    spec = rigs / DOG_ID / "rig.toml"
    spec.write_text(spec.read_text(encoding="utf-8").replace("palette", "# palette"), "utf-8")
    with pytest.raises(DesignError, match="needs its palette"):
        load_rig(DOG_ID, rigs)


def test_a_stray_file_in_the_video_folder_is_refused(tmp_path):
    folder = video_records(tmp_path, BACKGROUND)
    (folder / "notes.txt").write_text("x", encoding="utf-8")
    with pytest.raises(DesignError, match="does not belong"):
        load_background(folder, 1)


def test_an_unapproved_case_picture_is_named(tmp_path):
    folder = video_records(tmp_path, APPROVAL, view_box=None)
    case = {
        "assets": {"case_art": [{"path": "assets/books/x/interior/scene-2.svg", "sha256": SHA}]}
    }
    assert "scene-2.svg" in video_pack._approve_case_art(case, folder)[0]


def test_a_refused_case_loses_its_earlier_pack_files(tmp_path, monkeypatch):
    pack_folder = tmp_path / "video_pack"
    pack_folder.mkdir()
    for name in ("case-001.json", "case-002.json"):
        (pack_folder / name).write_text("{}", encoding="utf-8")
    art = {"path": "assets/books/x/interior/scene-1.svg", "sha256": SHA, "licence": "model-traced"}
    case = {"assets": {"case_art": [art]}, "story": {"cases": [{"value": {}}]}}
    monkeypatch.setattr(video_pack, "case_document", lambda *_: case)
    monkeypatch.setattr(video_pack, "load_sheet", lambda *_: b"sheet")  # ADR 0043, not tested here
    monkeypatch.setattr(video_pack, "render_picture", lambda _, png, __: png.write_bytes(b"png"))
    monkeypatch.setattr(video_pack, "_background", lambda *_: [])
    monkeypatch.setattr(video_pack, "_figure_sheets", lambda *_: [])
    marks = {1: (SimpleNamespace(use="video", filled=dict), b"")}
    results, removed = video_pack._case_packs(
        {"export": {}}, marks, pack_folder, tmp_path, None, "x"
    )
    # The case is held, not a refusal of the run, and its earlier pack is still taken away.
    assert results[0].document is None and "scene-1.svg" in results[0].problems[0]
    assert removed == ["case-001.json"]
    assert [path.name for path in pack_folder.iterdir()] == ["case-002.json"]


@pytest.fixture
def tmp_path(tmp_path):
    """A scratch book folder. Its parent holds `assets/`, as in the project (ADR 0008)."""
    book = tmp_path / "book"
    book.mkdir()
    return book
