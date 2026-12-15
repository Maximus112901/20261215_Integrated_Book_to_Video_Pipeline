"""The art licence gate refuses each case the owner named (ADR 0010)."""

from dataclasses import replace

import pytest
from art_data import SLUG, make_art_book, sha256_of

from kdp_longform.infrastructure.art_licences import ArtLicenceError, ArtLicences


@pytest.fixture
def setup(tmp_path):
    folder, book = make_art_book(tmp_path)
    assets = {asset.role: asset for asset in book.assets}
    return folder, assets


def _record(folder):
    return folder / "assets" / "LICENCES.toml"


def test_a_scene_with_a_valid_entry_is_cleared(setup):
    folder, assets = setup
    path = ArtLicences(folder).check(assets["case_art[0]"])
    assert path == folder / "assets" / "case-1.svg"


def test_a_missing_entry_is_refused(setup):
    folder, assets = setup
    text = (
        _record(folder).read_text(encoding="utf-8").replace('file = "case-1.svg"', 'file = "x.svg"')
    )
    _record(folder).write_text(text, encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="no entry"):
        ArtLicences(folder).check(assets["case_art[0]"])


@pytest.mark.parametrize("value", ["false", '"yes"', "0"])
def test_commercial_use_that_is_not_true_is_refused(setup, value):
    folder, assets = setup
    text = _record(folder).read_text(encoding="utf-8")
    text = text.replace("commercial_use = true", f"commercial_use = {value}", 1)
    _record(folder).write_text(text, encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="commercial use"):
        ArtLicences(folder).check(assets["case_art[0]"])


def test_a_commercial_use_key_that_is_absent_is_refused(setup):
    folder, assets = setup
    text = _record(folder).read_text(encoding="utf-8").replace("commercial_use = true\n", "", 1)
    _record(folder).write_text(text, encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="commercial use"):
        ArtLicences(folder).check(assets["case_art[0]"])


def test_a_hash_that_differs_from_the_pack_is_refused(setup):
    folder, assets = setup
    (folder / "assets" / "case-1.svg").write_text("<svg/>", encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="sha256"):
        ArtLicences(folder).check(assets["case_art[0]"])


@pytest.mark.parametrize("result", ["like", "unchecked", ""])
def test_a_likeness_result_other_than_unlike_is_refused(setup, result):
    folder, assets = setup
    text = _record(folder).read_text(encoding="utf-8").replace('"unlike"', f'"{result}"')
    _record(folder).write_text(text, encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="likeness"):
        ArtLicences(folder).check(assets["case_art[0]"])


def test_a_likeness_block_without_a_result_is_refused(setup):
    folder, assets = setup
    text = _record(folder).read_text(encoding="utf-8").replace('result = "unlike"\n', "")
    _record(folder).write_text(text, encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="likeness"):
        ArtLicences(folder).check(assets["case_art[0]"])


def test_an_asset_without_a_licence_path_is_refused(setup):
    folder, assets = setup
    bare = replace(assets["case_art[0]"], licence_path=None)
    with pytest.raises(ArtLicenceError, match="no licence record"):
        ArtLicences(folder).check(bare)


def test_a_listed_file_that_is_missing_is_refused(setup):
    folder, assets = setup
    (folder / "assets" / "case-1.svg").unlink()
    with pytest.raises(ArtLicenceError, match="missing"):
        ArtLicences(folder).check(assets["case_art[0]"])


def test_an_unreadable_record_is_refused(setup):
    folder, assets = setup
    _record(folder).write_text("this is = not [toml", encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="cannot read"):
        ArtLicences(folder).check(assets["case_art[0]"])


def test_a_file_outside_its_record_folder_has_no_entry(setup):
    folder, assets = setup
    outside = replace(assets["case_art[0]"], path="elsewhere/case-1.svg")
    (folder / "elsewhere").mkdir()
    (folder / "elsewhere" / "case-1.svg").write_bytes(
        (folder / "assets" / "case-1.svg").read_bytes()
    )
    outside = replace(outside, sha256=sha256_of(folder / "elsewhere" / "case-1.svg"))
    with pytest.raises(ArtLicenceError, match="no entry"):
        ArtLicences(folder).check(outside)


def test_the_cover_is_cleared_by_the_valid_entry_for_its_art(setup):
    folder, assets = setup
    path = ArtLicences(folder).check_cover(assets["cover_pdf"], assets["cover_art"])
    assert path == folder / "book" / "out" / SLUG / "cover.pdf"


def test_a_null_cover_licence_is_refused(setup):
    folder, assets = setup
    bare = replace(assets["cover_pdf"], licence_path=None)
    with pytest.raises(ArtLicenceError, match="cover_pdf.licence is null"):
        ArtLicences(folder).check_cover(bare, assets["cover_art"])


def test_a_cover_with_no_art_entry_to_stand_on_is_refused(setup):
    folder, assets = setup
    with pytest.raises(ArtLicenceError, match="no entry"):
        ArtLicences(folder).check_cover(assets["cover_pdf"], None)


def test_the_cover_is_refused_when_its_art_entry_is_refused(setup):
    folder, assets = setup
    text = _record(folder).read_text(encoding="utf-8")
    _record(folder).write_text(text.replace("commercial_use = true", "commercial_use = false"))
    with pytest.raises(ArtLicenceError, match="commercial use"):
        ArtLicences(folder).check_cover(assets["cover_pdf"], assets["cover_art"])


def test_the_cover_pdf_hash_is_checked_too(setup):
    folder, assets = setup
    (folder / "book" / "out" / SLUG / "cover.pdf").write_bytes(b"%PDF-1.4 changed")
    with pytest.raises(ArtLicenceError, match="sha256"):
        ArtLicences(folder).check_cover(assets["cover_pdf"], assets["cover_art"])


def test_an_entry_for_the_pdf_itself_is_checked_strictly(setup):
    folder, assets = setup
    record = folder / "book" / "out" / SLUG / "LICENCES.toml"
    record.write_text(
        '[[asset]]\nfile = "cover.pdf"\nlicence = "own"\ncommercial_use = false\n', encoding="utf-8"
    )
    own = replace(assets["cover_pdf"], licence_path=f"book/out/{SLUG}/LICENCES.toml")
    with pytest.raises(ArtLicenceError, match="commercial use"):
        ArtLicences(folder).check_cover(own, assets["cover_art"])
