import json
import shutil
from pathlib import Path

import pytest
from briefs import add_brief_to_file
from pypdf import PdfReader

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.layout import POINTS_PER_INCH
from puzzlebook.design.edge import EDGE_PATHS

REPLY = Path(__file__).parent / "fixtures" / "replies" / "valid.txt"
FILES = {"interior.pdf", "cover.pdf", "listing.md", "disclosure.md", "provenance.json", "book.json"}
# These tests check the six files, not the renderer, so they use the fallback and need no Edge.
REPORTLAB = ["--renderer", "reportlab", "--template", "band"]
needs_edge = pytest.mark.skipif(
    not any(path.is_file() for path in EDGE_PATHS), reason="Microsoft Edge is not installed"
)


def _pasted_book(tmp_path) -> list[str]:
    db = ["--db", str(tmp_path / "t.db")]
    new = ["new-book", "--slug", "garden", "--title", "Garden Word Search", "--author", "A"]
    assert main([*db, *new, "--theme", "Garden", "--seed", "1", "--puzzles", "2"]) == 0
    add_brief_to_file(tmp_path / "t.db", "garden")
    paste = ["save-reply", "--book", "garden", "--chatbot", "Bot", "--file", str(REPLY)]
    assert main([*db, *paste, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    return db


def _export(db, folder, keyword="Garden") -> int:
    command = ["export", "--book", "garden", *REPORTLAB, "--keyword", keyword]
    return main(
        [*db, *command, "--related", "Plants", "--related", "Flowers", "--out", str(folder)]
    )


def test_export_writes_six_consistent_files(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    assert _export(db, tmp_path / "a") == 0
    assert {path.name for path in (tmp_path / "a").iterdir()} == FILES

    interior, cover = (PdfReader(tmp_path / "a" / f"{name}.pdf") for name in ("interior", "cover"))
    assert len(interior.pages) == 8 and len(cover.pages) == 1

    book = json.loads((tmp_path / "a" / "book.json").read_text(encoding="utf-8"))
    assert [item["subtheme"] for item in book["lists"]] == ["Fruit", "Vegetables"]
    assert book["format_version"] == 3 and book["book"]["seed"] == 1
    assert book["cover"]["renderer"] == "reportlab" and book["cover"]["template"] == "band"
    assert book["interior_art"] is None
    assert book["cover"]["design"] is None and book["cover"]["edge_version"] is None

    provenance = json.loads((tmp_path / "a" / "provenance.json").read_text(encoding="utf-8"))
    assert {event["source"] for event in provenance["events"]} == {"llm"}
    assert len(provenance["algorithm"]["puzzle_seeds"]) == 2
    assert "text: YES, AI-generated" in (tmp_path / "a" / "disclosure.md").read_text("utf-8")
    out = capsys.readouterr().out
    assert "paperback slots this week" in out and "Similarity: no submitted book is close" in out

    assert _export(db, tmp_path / "b") == 0  # same database, same bytes
    for name in ("book.json", "provenance.json", "listing.md"):
        assert (tmp_path / "a" / name).read_bytes() == (tmp_path / "b" / name).read_bytes()


def test_export_refuses_bad_input_before_writing_anything(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    assert _export(db, tmp_path / "out", keyword="Fishing") == 1
    assert "does not contain the keyword" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()

    new = ["new-book", "--slug", "empty", "--title", "T", "--author", "A", "--theme", "X"]
    main([*db, *new, "--seed", "1"])
    empty = ["export", "--book", "empty", *REPORTLAB, "--keyword", "T"]
    assert (
        main([*db, *empty, "--related", "a", "--related", "b", "--out", str(tmp_path / "e")]) == 1
    )
    assert not (tmp_path / "e").exists()


def test_export_refuses_a_subtitle_the_cover_cannot_hold_before_writing(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    long_term = "backyard plants and small garden tools for all"
    command = ["export", "--book", "garden", *REPORTLAB, "--keyword", "Garden"]
    related = ["--related", long_term, "--related", long_term, "--out", str(tmp_path / "out")]
    assert main([*db, *command, *related]) == 1
    assert "lines on the cover" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


def _design_copy(tmp_path, *, licences: str | None = None) -> Path:
    folder = tmp_path / "designs" / "garden"
    shutil.copytree(Path("../assets/books") / "cozy-murder", folder)
    # Pin the story look: these tests cover the story path, whatever the owner's real design uses.
    (folder / "design.toml").write_text(
        'template = "story"\ntitle_font = "bebas-neue"\nsubtitle = "Large-Print Cases"\n'
        'art = "art.svg"\n\n[colours]\nbackground = "#1E1014"\naccent = "#E8742C"\n'
        'text = "#F3E6D0"\non_accent = "#1E1014"\n',
        encoding="utf-8",
    )
    if licences is not None:
        (folder / "LICENCES.toml").write_text(licences, encoding="utf-8")
    return folder


def _edge_export(db, folder, *extra) -> int:
    command = ["export", "--book", "garden", "--keyword", "Garden", *extra]
    related = ["--related", "Plants", "--related", "Flowers", "--out", str(folder)]
    return main([*db, *command, *related])


def test_edge_export_refuses_before_writing_when_edge_is_missing(tmp_path, capsys, monkeypatch):
    from puzzlebook.design import EdgeError

    def no_edge(_config):
        raise EdgeError("Microsoft Edge was not found")

    monkeypatch.setattr("puzzlebook.export.find_edge", no_edge)
    db = _pasted_book(tmp_path)
    assert _edge_export(db, tmp_path / "out", "--design", str(_design_copy(tmp_path))) == 1
    assert "--renderer reportlab" in capsys.readouterr().err  # the way out is named
    assert not (tmp_path / "out").exists()


def test_edge_export_needs_to_know_who_drew_the_template(tmp_path, capsys, monkeypatch):
    monkeypatch.setattr("puzzlebook.export.find_edge", lambda _config: Path("msedge.exe"))
    db = _pasted_book(tmp_path)
    assert _edge_export(db, tmp_path / "out", "--design", str(_design_copy(tmp_path))) == 1
    assert "Say who drew this cover template" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
    main([*db, "disclosure", "--book", "garden"])
    assert "images: No" in capsys.readouterr().out  # nothing was recorded by the refusal


def test_story_export_checks_the_subtitle_before_writing_anything(tmp_path, capsys, monkeypatch):
    def too_long(*_args):
        raise ValueError("The subtitle does not fit between the title and the author")

    monkeypatch.setattr("puzzlebook.export.find_edge", lambda _config: Path("msedge.exe"))
    monkeypatch.setattr("puzzlebook.export.story_subtitle", too_long)
    db = _pasted_book(tmp_path)
    assert (
        _edge_export(
            db, tmp_path / "out", "--design", str(_design_copy(tmp_path)), "--chatbot", "B"
        )
        == 1
    )
    assert "does not fit between the title" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
    main([*db, "disclosure", "--book", "garden"])
    assert "images: No" in capsys.readouterr().out  # no cover event was recorded


def test_edge_export_refuses_a_design_without_a_licence_before_writing(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    folder = _design_copy(tmp_path, licences="")
    assert _edge_export(db, tmp_path / "out", "--design", str(folder), "--chatbot", "Bot") == 1
    assert "no entry for the art file" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()


@needs_edge
def test_edge_export_records_the_design_and_the_images_answer(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    folder = _design_copy(tmp_path)
    assert _edge_export(db, tmp_path / "out", "--design", str(folder), "--chatbot", "Bot") == 0
    out = capsys.readouterr().out
    assert "Licence: font" in out and "images: YES" in out

    page = PdfReader(tmp_path / "out" / "cover.pdf").pages[0]
    geometry = cover_geometry(load_config(), 8)
    assert abs(float(page.mediabox.width) - geometry.width) < 0.01
    assert abs(float(page.mediabox.height) - geometry.height) < 0.01
    assert geometry.width / POINTS_PER_INCH > 12  # a full wrap, not a single front panel

    cover = json.loads((tmp_path / "out" / "book.json").read_text(encoding="utf-8"))["cover"]
    assert cover["renderer"] == "edge" and cover["template"] == "story" and cover["writer"] == "Bot"
    assert cover["design"] == "garden" and len(cover["design_hash"]) == 64
    assert cover["edge_version"] and cover["fingerprint"] != cover["design_hash"]


def test_export_refuses_a_book_far_below_its_target(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    new = ["new-book", "--slug", "big", "--title", "T", "--author", "A", "--theme", "Garden"]
    main([*db, *new, "--seed", "1", "--puzzles", "60"])
    add_brief_to_file(tmp_path / "t.db", "big")
    paste = ["save-reply", "--book", "big", "--chatbot", "Bot", "--file", str(REPLY)]
    main([*db, *paste, "--subtheme", "Fruit", "--subtheme", "Vegetables"])
    command = ["export", "--book", "big", *REPORTLAB, "--keyword", "Garden"]
    related = ["--related", "Plants", "--related", "Flowers", "--out", str(tmp_path / "big")]
    assert main([*db, *command, *related]) == 1
    assert "58 missing lists" in capsys.readouterr().err
    assert not (tmp_path / "big").exists()
