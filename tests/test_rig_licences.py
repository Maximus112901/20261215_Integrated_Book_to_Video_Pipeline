"""The licence gate for a rigged character (ADR 0011): every part must be cleared for video."""

import hashlib
from pathlib import Path

import pytest

from kdp_longform.domain.character import Character, CharacterPart
from kdp_longform.infrastructure.art_licences import ArtLicenceError, ArtLicences

RIG = "puzzlebook/assets/rigs/tester"
LIKENESS = '[asset.likeness]\nchecked_on = 2026-12-06\nchecked_by = "owner"\nresult = "unlike"\n'


def entry(name: str, video_use: str = "true", commercial: str = "true", likeness: str = "") -> str:
    return (
        f'[[asset]]\nfile = "{name}"\ncommercial_use = {commercial}\nvideo_use = {video_use}\n'
        f"{likeness}\n"
    )


def build(tmp_path: Path, **changes) -> tuple[Path, Character]:
    folder = tmp_path / "book"
    rig = folder / RIG
    rig.mkdir(parents=True)
    names = ["character_full.svg", "torso.svg", "head.svg"]
    hashes = {}
    for name in names:
        (rig / name).write_text(f"<svg>{name}</svg>", encoding="utf-8")
        hashes[name] = hashlib.sha256((rig / name).read_bytes()).hexdigest()
    record = entry("character_full.svg", likeness=changes.get("likeness", LIKENESS))
    record += entry("torso.svg", video_use=changes.get("torso_video", "true"))
    record += entry("head.svg", commercial=changes.get("head_commercial", "true"))
    (rig / "LICENCES.toml").write_text(record, encoding="utf-8")
    licence = f"{RIG}/LICENCES.toml"
    parts = (
        CharacterPart("torso", None, f"{RIG}/torso.svg", hashes["torso.svg"], licence,
                      (0, 0), 1, True, None),
        CharacterPart("head", "torso", f"{RIG}/head.svg", hashes["head.svg"], licence,
                      (0, 0), 2, True, None),
    )  # fmt: skip
    character = Character(
        "tester", "Tester", "owner", (0, 0, 10, 10),
        f"{RIG}/character_full.svg", hashes["character_full.svg"], licence, parts,
    )  # fmt: skip
    return folder, character


def test_a_fully_cleared_rig_returns_every_part_path(tmp_path):
    folder, character = build(tmp_path)
    cleared = ArtLicences(folder).check_character(character)
    assert set(cleared) == {"torso", "head"}
    assert cleared["head"] == folder / RIG / "head.svg"


def test_a_part_not_cleared_for_video_is_refused(tmp_path):
    folder, character = build(tmp_path, torso_video="false")
    with pytest.raises(ArtLicenceError, match="video use"):
        ArtLicences(folder).check_character(character)


def test_a_part_not_cleared_for_commercial_use_is_refused(tmp_path):
    folder, character = build(tmp_path, head_commercial="false")
    with pytest.raises(ArtLicenceError, match="commercial use"):
        ArtLicences(folder).check_character(character)


def test_a_missing_likeness_record_is_refused(tmp_path):
    folder, character = build(tmp_path, likeness="")
    with pytest.raises(ArtLicenceError, match="likeness"):
        ArtLicences(folder).check_character(character)


def test_a_likeness_result_other_than_unlike_is_refused(tmp_path):
    folder, character = build(tmp_path, likeness=LIKENESS.replace("unlike", "similar"))
    with pytest.raises(ArtLicenceError, match="likeness result"):
        ArtLicences(folder).check_character(character)


def test_a_changed_part_file_is_refused(tmp_path):
    folder, character = build(tmp_path)
    (folder / RIG / "head.svg").write_text("<svg>changed</svg>", encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="sha256"):
        ArtLicences(folder).check_character(character)


def test_a_missing_part_file_is_refused(tmp_path):
    folder, character = build(tmp_path)
    (folder / RIG / "torso.svg").unlink()
    with pytest.raises(ArtLicenceError, match="missing"):
        ArtLicences(folder).check_character(character)


def test_build_art_draws_a_cleared_rig_and_skips_an_uncleared_one(tmp_path, settings):
    from dataclasses import replace

    from kdp_longform.domain.book import Book
    from kdp_longform.infrastructure.art_library import build_art
    from kdp_longform.infrastructure.pymupdf_rasteriser import PyMuPdfRasteriser

    folder, character = build(tmp_path)
    book = Book.__new__(Book)  # only `assets`, `characters` and `title` are read here
    object.__setattr__(book, "assets", ())
    object.__setattr__(book, "characters", (character,))
    rasteriser = PyMuPdfRasteriser(tmp_path / "cache")
    result = build_art(book, folder, settings, rasteriser)
    assert result.art is not None and result.art.rig is not None
    assert result.art.rig.character.character_id == "tester"
    assert character.full_path in result.art.files()

    (folder / RIG / "head.svg").write_text("<svg>changed</svg>", encoding="utf-8")
    broken = build_art(book, folder, settings, rasteriser)
    assert broken.art is None
    assert any("character scenes not drawn" in note for note in broken.notes)
    off = replace(settings, art=replace(settings.art, enabled=False))
    assert build_art(book, folder, off, rasteriser).art is None
