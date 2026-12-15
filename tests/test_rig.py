"""The rig gate and the video pack's character block (ADR 0036). Folders are made in tmp_path."""

from pathlib import Path
from types import SimpleNamespace

import pytest

from puzzlebook import video_pack
from puzzlebook.design import DesignError
from puzzlebook.design.rig import (
    FULL_ART,
    REQUIRED_PARTS,
    character_file_problems,
    load_rig,
    rig_asset,
)
from puzzlebook.video_pack_checks import document_problems

ID = "test-figure"
PALETTE = ["#84290A", "#F8BE9C"]
# part: (parent, z, swap, rest, pivot). Invented; the real figure has the same shape.
PARTS = {
    "torso": (None, 20, None, True, (50, 100)),
    "arm_left": ("torso", 30, None, True, (30, 60)),
    "arm_right": ("torso", 30, None, True, (70, 60)),
    "forearm_left": ("arm_left", 31, None, True, (25, 85)),
    "forearm_right": ("arm_right", 31, None, True, (75, 85)),
    "head": ("torso", 40, None, True, (50, 40)),
    "eyes_open": ("head", 50, "eyes", True, (50, 40)),
    "eyes_closed": ("head", 50, "eyes", False, (50, 40)),
    "mouth_closed": ("head", 50, "mouth", True, (50, 40)),
    "mouth_open": ("head", 50, "mouth", False, (50, 40)),
    "mouth_wide": ("head", 50, "mouth", False, (50, 40)),
}
HAND_DRAWN = {"eyes_closed", "mouth_closed", "mouth_open", "mouth_wide"}
LIKENESS = (
    'checked_on = 2026-12-06\nchecked_by = "{by}"\n'
    'compared_with = "invented test search"\nresult = "unlike"\n'
)


def _svg(paths: str, view_box: str = "0 0 100 150") -> str:
    return f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="{view_box}">{paths}</svg>'


def _path(index: int, fill: str = PALETTE[0]) -> str:
    left = 5 * index
    return f'<path d="M{left} 10 L{left + 4} 10 L{left + 4} 20 Z" fill="{fill}"/>'


def _entry(file: str, extra: str = "", traced: bool = True, rig_id: str = ID) -> str:
    part = (
        f'\n[[asset.part]]\nname = "{file}"\nmodel = "FLUX.2 klein 4B fp8"\n'
        'model_licence = "Apache-2.0"\nseed = 1\nprompt = "invented"\n'
        f'reference = "rig-pose.png"\ntracer = "invented"\ncharacter = "{rig_id}"\n'
    )
    return (
        f'\n[[asset]]\nfile = "{file}"\nsource = "invented for a test"\n'
        f'licence = "{"model-traced" if traced else "claude-drawn"}"\n'
        'commercial_use = true\nvideo_use = true\nvideo_use_basis = "invented basis, 2026-12-06"\n'
        + (part if traced else "")
        + extra
    )


def build_rig(root: Path, parts: dict = PARTS, rig_id: str = ID, extra_toml: str = "") -> Path:
    """A rig that passes, at root/puzzlebook/assets/rigs/<rig_id>. Returns the rigs folder."""
    rigs = root / "puzzlebook" / "assets" / "rigs"
    folder = rigs / rig_id
    (folder / "reference").mkdir(parents=True)
    (folder / "reference" / "rig-pose.png").write_bytes(b"png")
    toml = f'id = "{rig_id}"\nname = "Test Figure"\nname_source = "owner"\n'
    toml += "viewbox = [0, 0, 100, 150]\n" + extra_toml
    ordered = sorted(parts, key=lambda name: (parts[name][1], name))
    likeness = "\n[asset.likeness]\n" + LIKENESS.format(by="owner")
    licences = _entry(FULL_ART, likeness, rig_id=rig_id)
    rest_paths = []
    for index, name in enumerate(ordered):
        parent, z, swap, rest, pivot = parts[name]
        toml += f"\n[parts.{name}]\npivot = {list(pivot)}\nz = {z}\nrest = {str(rest).lower()}\n"
        toml += f'parent = "{parent}"\n' if parent else ""
        toml += f'swap = "{swap}"\n' if swap else ""
        art = _path(index)
        (folder / f"{name}.svg").write_text(_svg(art), encoding="utf-8")
        rest_paths += [art] if rest else []
        extra = f'\nlikeness_of = "{FULL_ART}"\n'
        # The last key sits in the entry table, so write it before the part table.
        entry = _entry(f"{name}.svg", traced=name not in HAND_DRAWN, rig_id=rig_id).replace(
            "commercial_use = true\n", "commercial_use = true\n" + extra.strip() + "\n", 1
        )
        licences += entry
    (folder / FULL_ART).write_text(_svg("".join(rest_paths)), encoding="utf-8")
    (folder / "rig.toml").write_text(toml, encoding="utf-8")
    (folder / "LICENCES.toml").write_text(licences, encoding="utf-8")
    return rigs


def _load(rigs: Path):
    return load_rig(ID, rigs, PALETTE)


def _edit(rigs: Path, file: str, old: str, new: str) -> None:
    path = rigs / ID / file
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, 1), encoding="utf-8")


def test_a_good_rig_loads_and_gives_the_pack_entry(tmp_path):
    entry = rig_asset(_load(build_rig(tmp_path)))
    assert entry["id"] == ID and entry["name_source"] == "owner"
    assert [part["part"] for part in entry["parts"]][:2] == ["torso", "arm_left"]
    assert entry["full"]["path"] == f"puzzlebook/assets/rigs/{ID}/{FULL_ART}"
    assert "\\" not in str(entry)
    assert {part["part"] for part in entry["parts"]} == set(REQUIRED_PARTS)
    assert entry["role"] == "detective" and "poses" not in entry
    document = {
        "book": {
            "amazon_url": "https://www.amazon.com/dp/B000000000",
            "series_line": None,
            "puzzle_count": 0,
            "mystery_count": 0,
        },
        "export": {"book_json_sha256": "0" * 64, "interior_sha256": "0" * 64},
        "puzzles": [],
        "skipped": [],
        "assets": {
            "cover_pdf": {"licence": None, "path": "a", "sha256": ""},
            "characters": [entry],
        },
    }
    assert document_problems(document) == []
    assert character_file_problems([entry], tmp_path) == []


def test_a_changed_file_no_longer_matches_its_hash(tmp_path):
    rigs = build_rig(tmp_path)
    entry = rig_asset(_load(rigs))
    _edit(rigs, "head.svg", "<path", "<path ")
    assert any("sha256" in problem for problem in character_file_problems([entry], tmp_path))


def test_a_licence_file_without_the_entry_is_named(tmp_path):
    rigs = build_rig(tmp_path)
    entry = rig_asset(_load(rigs))
    _edit(rigs, "LICENCES.toml", 'file = "head.svg"', 'file = "skull.svg"')
    assert any("no entry for head.svg" in p for p in character_file_problems([entry], tmp_path))
    with pytest.raises(DesignError, match="entries differ"):
        _load(rigs)


def test_commercial_use_false_is_refused(tmp_path):
    rigs = build_rig(tmp_path)
    _edit(rigs, "LICENCES.toml", "commercial_use = true", "commercial_use = false")
    with pytest.raises(DesignError, match="commercial_use = false"):
        _load(rigs)


def test_video_use_false_is_refused_with_its_basis(tmp_path):
    rigs = build_rig(tmp_path)
    _edit(rigs, "LICENCES.toml", "video_use = true", "video_use = false")
    with pytest.raises(DesignError, match="video_use = false.*invented basis"):
        _load(rigs)


@pytest.mark.parametrize("signer", ["claude", None])
def test_the_full_figure_needs_the_owners_likeness_record(tmp_path, signer):
    rigs = build_rig(tmp_path)
    if signer:
        _edit(rigs, "LICENCES.toml", 'checked_by = "owner"', f'checked_by = "{signer}"')
    else:
        _edit(rigs, "LICENCES.toml", "[asset.likeness]", "[asset.note]")
    with pytest.raises(DesignError, match="owner|note|Extra"):
        _load(rigs)


def test_a_full_figure_that_differs_from_the_rest_parts_is_refused(tmp_path):
    rigs = build_rig(tmp_path)
    _edit(rigs, FULL_ART, 'd="M0 10', 'd="M1 10')
    with pytest.raises(DesignError, match="not the paths of the rest-pose parts"):
        _load(rigs)


def test_an_alternative_part_may_not_be_in_the_full_figure(tmp_path):
    rigs = build_rig(tmp_path)
    folder = rigs / ID
    extra = (folder / "eyes_closed.svg").read_text(encoding="utf-8")
    full = (folder / FULL_ART).read_text(encoding="utf-8")
    inner = extra.split(">", 1)[1].rsplit("</svg>", 1)[0]
    (folder / FULL_ART).write_text(full.replace("</svg>", inner + "</svg>"), encoding="utf-8")
    with pytest.raises(DesignError, match="not the paths"):
        _load(rigs)


def test_an_svg_with_another_viewbox_is_refused(tmp_path):
    rigs = build_rig(tmp_path)
    _edit(rigs, "head.svg", 'viewBox="0 0 100 150"', 'viewBox="0 0 100 160"')
    with pytest.raises(DesignError, match="viewBox is not the rig's"):
        _load(rigs)


@pytest.mark.parametrize(
    ("old", "new", "message"),
    [
        ("<path", '<path transform="translate(1,1)"', "transform"),
        ('fill="#84290A"/>', 'fill="#123456"/>', "colour anchor|not in art_palette"),
        ("<path", '<image href="#a"/><path', "image|may hold only"),
        ('d="M25 10 L29 10 L29 20 Z"', 'd="M0 0 L100 0 L100 150 L0 150 Z"', "background"),
        ("M", "m", "absolute"),
    ],
)
def test_a_part_must_be_flat_path_art(tmp_path, old, new, message):
    rigs = build_rig(tmp_path)
    _edit(rigs, "torso.svg" if "M25" not in old else "head.svg", old, new)
    with pytest.raises(DesignError, match=message):
        _load(rigs)


def test_a_missing_required_part_is_refused(tmp_path):
    rigs = build_rig(tmp_path)
    _edit(rigs, "rig.toml", "[parts.mouth_wide]", "[parts.legs]")
    with pytest.raises(DesignError, match="mouth_wide"):
        _load(rigs)


def _fake_pack(monkeypatch, character):
    pack = SimpleNamespace(pack=SimpleNamespace(character=character, companion=None))
    monkeypatch.setattr(video_pack, "load_pack", lambda _: pack)


def test_a_pack_without_a_character_or_a_rig_gives_no_key(tmp_path, monkeypatch):
    rigs = build_rig(tmp_path)
    assert video_pack.character_assets(None, rigs, PALETTE) is None
    _fake_pack(monkeypatch, None)
    assert video_pack.character_assets("eras.v1", rigs, PALETTE) is None
    _fake_pack(monkeypatch, "other-figure")  # a character with no rig folder
    assert video_pack.character_assets("eras.v9", rigs, PALETTE) is None


def test_a_pack_with_a_rigged_character_gives_relative_forward_slash_paths(tmp_path, monkeypatch):
    rigs = build_rig(tmp_path)
    _fake_pack(monkeypatch, ID)
    characters = video_pack.character_assets("haunted.v1", rigs, PALETTE)
    assert [entry["id"] for entry in characters] == [ID]
    paths = [characters[0]["full"]["path"]] + [part["path"] for part in characters[0]["parts"]]
    assert all(path.startswith("puzzlebook/assets/rigs/") and "\\" not in path for path in paths)
