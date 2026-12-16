"""The pre-flight panel (B5) and the large print beat check."""

import json
from datetime import date
from pathlib import Path

import pytest
from reportlab.pdfgen.canvas import Canvas

from puzzlebook.cli import main
from puzzlebook.compliance.preflight import (
    FAIL,
    PASS,
    WARN,
    preflight,
    record_previewer_approval,
)
from puzzlebook.config import load_config
from puzzlebook.core.pdf import large_print_beat_problem, register_fonts
from puzzlebook.puzzles.base import BODY_FONT

CONFIG = load_config()
TITLE, AUTHOR, SUBTITLE = "Garden Word Search", "A. Author", "4 Garden Puzzles"


def _text_page(canvas: Canvas, *lines: str, size: float = 12) -> None:
    canvas.setFont(BODY_FONT, size)
    for i, line in enumerate(lines):
        canvas.drawString(72, 500 - 40 * i, line)
    canvas.showPage()


def _pdf(path: Path, pages: list) -> None:
    register_fonts(CONFIG)
    canvas = Canvas(str(path), initialFontName=BODY_FONT)
    for draw in pages:
        draw(canvas)
    canvas.save()


def _listing(folder: Path, description: str = "4 puzzles.") -> None:
    (folder / "listing.md").write_text(
        f"# {TITLE}\n\n**Subtitle:** {SUBTITLE}\n\n## Keywords\n1. garden\n\n"
        f"## Description\n\n{description}\n\n_Filled from a template._\n",
        encoding="utf-8",
    )


@pytest.fixture
def export(tmp_path: Path) -> Path:
    folder = tmp_path / "out"
    folder.mkdir()
    title_page = lambda canvas: _text_page(canvas, TITLE, AUTHOR)  # noqa: E731
    _pdf(folder / "interior.pdf", [title_page, title_page])
    _pdf(folder / "cover.pdf", [lambda canvas: _text_page(canvas, TITLE, SUBTITLE, AUTHOR)])
    _listing(folder)
    book = {"book": {"title": TITLE, "author": AUTHOR}}
    (folder / "book.json").write_text(json.dumps(book), encoding="utf-8")
    return folder


def _checks(export: Path) -> dict:
    return {check.name: check for check in preflight(export.parent, "garden", export, CONFIG)}


def _not_passing(export: Path) -> dict[str, str]:
    return {name: check.status for name, check in _checks(export).items() if check.status != PASS}


def test_a_clean_export_only_lacks_the_owners_previewer_record(export: Path):
    assert _not_passing(export) == {"Previewer approved (owner)": WARN}


def test_faults_in_the_interior_are_reported(export: Path):
    def bad(canvas: Canvas) -> None:
        canvas.setLineWidth(0.25)
        canvas.line(10, 10, 100, 100)
        canvas.setFillGray(0.95)
        canvas.rect(100, 100, 50, 50, stroke=0, fill=1)
        canvas.setFillGray(0)
        canvas.setFont("Helvetica", 12)  # a font that ReportLab does not embed
        canvas.drawString(72, 700, TITLE)
        _text_page(canvas, AUTHOR, size=5)

    blank = lambda canvas: canvas.showPage()  # noqa: E731
    text = lambda canvas: _text_page(canvas, "End")  # noqa: E731
    _pdf(export / "interior.pdf", [bad, blank, blank, blank, blank, blank, text])
    assert _not_passing(export) == {
        "Even page count": WARN,
        "Blank pages": FAIL,
        "Fonts embedded (interior)": FAIL,
        "Text size (interior)": FAIL,
        "Line width": WARN,
        "Grey fill": WARN,
        "Previewer approved (owner)": WARN,
    }


def test_ten_blank_pages_at_the_end_pass_and_a_scaled_thin_line_does_not(export: Path):
    def scaled(canvas: Canvas) -> None:
        canvas.scale(0.1, 0.1)
        canvas.setLineWidth(2)  # 0.2 pt on paper
        canvas.line(10, 10, 100, 100)
        _text_page(canvas, TITLE, AUTHOR, size=200)

    blank = lambda canvas: canvas.showPage()  # noqa: E731
    _pdf(export / "interior.pdf", [scaled, *[blank] * 10])
    found = _checks(export)
    assert found["Blank pages"].status == PASS
    assert found["Line width"].status == WARN


def test_names_that_differ_and_risky_wording_warn(export: Path):
    _pdf(export / "cover.pdf", [lambda canvas: _text_page(canvas, "Other Book", "B. Writer")])
    _listing(export, "A best value box set, guaranteed.")
    found = _checks(export)
    for name in ("Title matches", "Author matches", "Subtitle not cut"):
        assert found[name].status == WARN
    assert "box set, guaranteed" in found["Bundle and claim wording"].detail


def test_the_previewer_record_is_void_after_a_file_changes(export: Path):
    record_previewer_approval(export.parent, "garden", export, date(2026, 12, 16))
    assert _checks(export)["Previewer approved (owner)"].status == PASS
    _pdf(export / "cover.pdf", [lambda canvas: _text_page(canvas, "changed")])
    assert "changed since" in _checks(export)["Previewer approved (owner)"].detail


def test_an_export_that_is_missing_or_damaged_is_refused(export: Path):
    (export / "cover.pdf").write_bytes(b"not a pdf")
    with pytest.raises(ValueError, match="could not be read"):
        preflight(export.parent, "garden", export, CONFIG)
    (export / "cover.pdf").unlink()
    with pytest.raises(ValueError, match="export first"):
        preflight(export.parent, "garden", export, CONFIG)


def test_a_shell_without_a_terminal_cannot_record_the_previewer(tmp_path: Path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    new = ["new-book", "--slug", "garden", "--title", TITLE, "--author", AUTHOR]
    assert main([*db, *new, "--theme", "Garden", "--seed", "1"]) == 0
    out = ["--book", "garden", "--out", str(tmp_path / "none")]
    assert main([*db, "previewer-approved", *out]) != 0
    assert "interactive terminal" in capsys.readouterr().err


def test_a_beat_is_checked_against_the_large_print_scale():
    large = CONFIG.for_book(None, True)
    long_beat = "A very long beat that keeps going. " * 12
    assert large_print_beat_problem("A short beat.", large) is None
    assert "does not fit" in large_print_beat_problem(long_beat, large)
    assert large_print_beat_problem(long_beat, CONFIG) is None  # not a large print book
