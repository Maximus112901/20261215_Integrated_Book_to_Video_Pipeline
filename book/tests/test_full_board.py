"""A pack with full_board prints motives, times and methods beside suspects, places and items."""

from io import BytesIO

import pytest
from pydantic import ValidationError
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas

from puzzlebook.config import load_config
from puzzlebook.core.layout import page_geometry
from puzzlebook.core.pdf import register_fonts
from puzzlebook.core.story_pages import draw_case_board, draw_verdict
from puzzlebook.core.story_shape import StoryMystery
from puzzlebook.story import load_pack

CONFIG = load_config()
EXTRA = [
    ("Motives", ["Fear", "Debt", "Envy", "Greed"]),
    ("Times", ["Supper", "Dawn", "Noon", "Night"]),
    ("Methods", ["Dosing", "Hiding", "Locking", "Burning"]),
]


def mystery(extra_lists=()) -> StoryMystery:
    return StoryMystery(
        port="Hall",
        suspects=["Widow", "Doctor", "Butler", "Cook"],
        places=["Pantry", "Library", "Great Hall", "Kitchen"],
        items=["Tonic", "Spice Jar", "Goblet", "Ladle"],
        extra_lists=list(extra_lists),
        hints=["a", "b", "c"],
        first_puzzle=0,
        puzzle_count=10,
    )


def page_texts(record: StoryMystery) -> list[str]:
    geometry = page_geometry(CONFIG, 7, 170)
    output = BytesIO()
    register_fonts(CONFIG)
    canvas = Canvas(output, pagesize=(geometry.width, geometry.height))
    draw_case_board(canvas, geometry, record, 1)
    canvas.showPage()
    draw_verdict(canvas, geometry, record, 1, 96)
    canvas.showPage()
    canvas.save()
    return [page.extract_text() for page in PdfReader(output).pages]


def test_a_full_board_prints_all_six_lists_and_asks_for_all_six():
    board, verdict = page_texts(mystery(EXTRA))
    for heading, names in EXTRA:
        assert heading in board
        assert all(name in board for name in names)
    assert "the item, the motive, the time and the method" in " ".join(verdict.split())
    for answer in ("Motive", "Time", "Method"):
        assert answer in verdict.splitlines()


def test_a_board_without_extra_lists_asks_for_three():
    board, verdict = page_texts(mystery())
    assert "Motives" not in board
    assert "the culprit, the place and the item." in " ".join(verdict.split())


def test_only_a_rich_pack_can_print_a_full_board():
    wintermere = load_pack("wintermere.v1").pack
    assert wintermere.full_board
    record = wintermere.model_dump() | {"rich": None, "prologue": None}
    with pytest.raises(ValidationError, match="full_board"):
        type(wintermere).model_validate(record)
