"""The art gate through the command line: refusals stop a still, a missing cover does not."""

import json
import shutil

import pytest
from art_data import ROOT, SLUG, make_art_book

from kdp_longform.domain.art import ArtImage, ArtSet
from kdp_longform.infrastructure.art_library import ArtBuild
from kdp_longform.main import _print_art_report, main


@pytest.fixture
def root(tmp_path, font_folder):
    shutil.copytree(ROOT / "config", tmp_path / "config")
    shutil.copytree(font_folder, tmp_path.parent / "assets" / "fonts")
    folder, _ = make_art_book(tmp_path)
    return tmp_path, folder


def _still(tmp_path, *extra):
    return main(["--root", str(tmp_path), "still", "--book", SLUG, "--puzzle", "1", *extra])


def _record(folder):
    return folder / "assets" / "LICENCES.toml"


def test_a_still_with_cleared_art_draws_it_and_fills_the_raster_cache(root, capsys):
    tmp_path, _ = root
    assert _still(tmp_path) == 0
    assert list((tmp_path / "cache" / "raster").glob("*.png"))
    assert "warning" not in capsys.readouterr().err


def test_a_changed_scene_file_refuses_the_still(root, capsys):
    tmp_path, folder = root
    (folder / "assets" / "case-1.svg").write_text("<svg/>", encoding="utf-8")
    assert _still(tmp_path) == 1
    assert "sha256" in capsys.readouterr().err


def test_a_changed_hash_in_the_pack_refuses_the_still(root, capsys):
    tmp_path, folder = root
    pack = tmp_path / "input" / "books" / SLUG / "video_pack.json"
    data = json.loads(pack.read_text(encoding="utf-8"))
    data["assets"]["case_art"][0]["sha256"] = "1" * 64
    pack.write_text(json.dumps(data), encoding="utf-8")
    assert _still(tmp_path) == 1
    assert "sha256" in capsys.readouterr().err


def test_commercial_use_false_refuses_the_still(root, capsys):
    tmp_path, folder = root
    text = _record(folder).read_text(encoding="utf-8").replace("= true", "= false", 1)
    _record(folder).write_text(text, encoding="utf-8")
    assert _still(tmp_path) == 1
    assert "commercial use" in capsys.readouterr().err


def test_a_removed_entry_refuses_the_still(root, capsys):
    tmp_path, folder = root
    text = _record(folder).read_text(encoding="utf-8").replace('file = "case-1.svg"', 'file = "x"')
    _record(folder).write_text(text, encoding="utf-8")
    assert _still(tmp_path) == 1
    assert "no entry" in capsys.readouterr().err


def test_a_likeness_result_other_than_unlike_refuses_the_still(root, capsys):
    tmp_path, folder = root
    text = _record(folder).read_text(encoding="utf-8").replace('"unlike"', '"similar"')
    _record(folder).write_text(text, encoding="utf-8")
    assert _still(tmp_path) == 1
    assert "likeness" in capsys.readouterr().err


def test_a_null_cover_licence_gives_the_text_badge_and_the_render_goes_on(root, capsys):
    tmp_path, folder = root
    pack = tmp_path / "input" / "books" / SLUG / "video_pack.json"
    data = json.loads(pack.read_text(encoding="utf-8"))
    data["assets"]["cover_pdf"]["licence"] = None
    pack.write_text(json.dumps(data), encoding="utf-8")
    assert _still(tmp_path) == 0
    assert "cover not drawn, text badge only" in capsys.readouterr().err


def test_no_art_skips_the_gate_and_draws_no_art(root, capsys):
    tmp_path, folder = root
    (folder / "assets" / "case-1.svg").write_text("<svg/>", encoding="utf-8")  # would be refused
    assert _still(tmp_path, "--no-art") == 0
    assert not (tmp_path / "cache").exists()


def test_an_unknown_screen_in_a_still_needs_a_spec(root, capsys):
    tmp_path, _ = root
    code = main(["--root", str(tmp_path), "still", "--book", SLUG, "--screen", "book"])
    assert code == 1 and "--spec" in capsys.readouterr().err


def test_the_report_lists_the_art_files_and_the_ai_use_reminder(capsys):
    art = ArtSet(
        (ArtImage("a.png", 4, 3, "designs/scene-1.svg"),), ArtImage("c.png", 3, 4, "c.pdf")
    )
    _print_art_report(ArtBuild(art, ()))
    out = capsys.readouterr().out
    assert "art files used: 2" in out
    assert "designs/scene-1.svg" in out and "c.pdf" in out
    assert "AI-generated and flat" in out and "may not apply to non-realistic" in out
    assert "You decide at upload" in out


def test_the_report_says_so_when_no_art_was_used(capsys):
    _print_art_report(ArtBuild(None, ()))
    out = capsys.readouterr().out
    assert "art files used: 0" in out and "AI-generated" not in out
