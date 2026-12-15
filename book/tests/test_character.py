"""The series character folder and its licence gate (ADR 0029)."""

import hashlib
from pathlib import Path

import pytest

from puzzlebook.cli import main
from puzzlebook.design import DesignError, load_character
from puzzlebook.design import character as character_module
from puzzlebook.design.design_folder import ArtPart

ID = "demo-sleuth"
MASTER_PNG = b"not really a png, only bytes to hash"


def _svg(fill: str, extra: str = "") -> str:
    return (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
        f'<rect width="10" height="10" fill="{fill}"{extra}/></svg>'
    )


LIKENESS = (
    "[asset.likeness]\nchecked_on = 2026-12-05\n"
    'checked_by = "owner"\ncompared_with = "a search for look-alikes"\nresult = "unlike"\n'
)


def _entry(file: str, reference: str, *, character: str = ID, likeness: str = "") -> str:
    return (
        f'[[asset]]\nfile = "{file}"\nsource = "test"\nlicence = "model-traced"\n'
        "commercial_use = true\n"
        f'[[asset.part]]\nname = "figure"\nmodel = "test model"\nmodel_licence = "Apache-2.0"\n'
        f'seed = 1\nprompt = "a figure"\nreference = "{reference}"\ntracer = "test"\n'
        f'character = "{character}"\n{likeness}'
    )


def _folder(
    tmp_path: Path,
    *,
    master_svg: str = _svg("#5A1060"),
    pose_svg: str = _svg("#595959"),
    master_entry: str | None = None,
    pose_entry: str | None = None,
    sha256: str = hashlib.sha256(MASTER_PNG).hexdigest(),
    grey: str = "#595959",
    description: str = "A woman with curly hair and glasses.",
) -> Path:
    folder = tmp_path / ID
    (folder / "reference").mkdir(parents=True)
    (folder / "reference" / "master.png").write_bytes(MASTER_PNG)
    (folder / "reference" / "p1.png").write_bytes(b"pose draft")
    (folder / "character.toml").write_text(
        f'id = "{ID}"\ndescription = "{description}"\n'
        'features = ["hair", "glasses", "coat", "gloves", "bag"]\n'
        f'master_reference = "master.png"\nmaster_sha256 = "{sha256}"\n'
        f'[grey_anchors]\n"#5B0F5E" = "{grey}"\n'
        '[colour_anchors]\n"#5B0F5E" = "#5A1060"\n',
        encoding="utf-8",
    )
    (folder / "master.svg").write_text(master_svg, encoding="utf-8")
    (folder / "pose-p1.svg").write_text(pose_svg, encoding="utf-8")
    if master_entry is None:
        master_entry = _entry("master.svg", "master.png", likeness=LIKENESS)
    if pose_entry is None:
        pose_entry = _entry("pose-p1.svg", "p1.png")
    (folder / "LICENCES.toml").write_text(master_entry + pose_entry, encoding="utf-8")
    return folder


def test_a_cleared_character_loads(tmp_path):
    _folder(tmp_path)
    character = load_character(ID, tmp_path)
    assert sorted(character.art) == ["master.svg", "pose-p1.svg"]
    assert any("likeness checked by owner" in line for line in character.licences)
    assert len(character.folder_hash) == 64


def test_the_folder_hash_follows_the_art(tmp_path):
    folder = _folder(tmp_path)
    first = load_character(ID, tmp_path).folder_hash
    (folder / "reference" / "p1.png").write_bytes(b"another draft")
    assert load_character(ID, tmp_path).folder_hash != first


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({"master_entry": ""}, "no entry for the art file 'master.svg'"),
        ({"pose_entry": ""}, "no entry for the art file 'pose-p1.svg'"),
        ({"master_entry": _entry("master.svg", "master.png")}, "likeness"),
        (
            {
                "master_entry": _entry(
                    "master.svg", "master.png", likeness=LIKENESS.replace('"owner"', '"claude"')
                )
            },
            "likeness",
        ),
        ({"pose_entry": _entry("pose-p1.svg", "gone.png")}, "reference must be"),
        ({"pose_entry": _entry("pose-p1.svg", "p1.png", character="other")}, "must say"),
        ({"sha256": "0" * 64}, "SHA-256"),
        ({"master_svg": _svg("#FF0000")}, "master.svg: Art fill"),
        ({"pose_svg": _svg("#5A1060")}, "pose-p1.svg: Art fill"),
        ({"pose_svg": _svg("#595959", ' stroke="#000000"')}, "outlines"),
        ({"pose_svg": "<svg><script/></svg>"}, "pose-p1.svg"),
        ({"grey": "#777777"}, "not one of the greys"),
        ({"description": "x" * 201}, "description"),
    ],
)
def test_a_folder_without_clearance_is_refused(tmp_path, changes, message):
    _folder(tmp_path, **changes)
    with pytest.raises(DesignError, match=message):
        load_character(ID, tmp_path)


@pytest.mark.parametrize(
    ("file", "message"),
    [
        ("character.toml", "Missing"),
        ("reference/master.png", "Missing master reference"),
        ("master.svg", "Missing"),
        ("pose-p1.svg", "lists missing art"),
        ("LICENCES.toml", "Missing"),
    ],
)
def test_a_missing_file_is_refused(tmp_path, file, message):
    (_folder(tmp_path) / file).unlink()
    with pytest.raises(DesignError, match=message):
        load_character(ID, tmp_path)


def test_an_id_that_is_a_path_is_refused(tmp_path):
    with pytest.raises(DesignError, match="Not a character id"):
        load_character("../designs", tmp_path)


def test_a_part_record_without_a_character_still_loads():
    part = ArtPart(
        name="anchor",
        model="test model",
        model_licence="Apache-2.0",
        seed=1,
        prompt="an anchor",
        reference="anchor.png",
        tracer="test",
    )
    assert part.character is None


def test_character_art_may_not_hold_a_case_scene(tmp_path):
    entry = _entry("pose-p1.svg", "p1.png") + 'scope = "scene"\n'
    _folder(tmp_path, pose_entry=entry)
    with pytest.raises(DesignError, match="may not hold a model scene"):
        load_character(ID, tmp_path)


def test_check_character_reports_and_fails(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(character_module, "CHARACTERS_DIR", tmp_path)
    _folder(tmp_path)
    assert main(["check-character", "--id", ID]) == 0
    assert "Folder hash:" in capsys.readouterr().out
    (tmp_path / ID / "master.svg").unlink()
    assert main(["check-character", "--id", ID]) == 1
    assert "Missing" in capsys.readouterr().err
