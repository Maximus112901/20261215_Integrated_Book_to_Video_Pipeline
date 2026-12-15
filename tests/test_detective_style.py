"""Detective decorations for story books: safe area, reproducibility, and plain books untouched."""

from dataclasses import replace
from io import BytesIO

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from test_story_pages import CONFIG, RULES, shape, story_session  # noqa: F401

from puzzlebook.content import book_spec
from puzzlebook.core.build import build_interior
from puzzlebook.core.detective_style import (
    draw_band_stamp,
    draw_fingerprint,
    draw_magnifier,
    draw_stamp,
    draw_tab_heading,
)
from puzzlebook.core.layout import page_geometry
from puzzlebook.core.pdf import register_fonts
from puzzlebook.core.story_pages import draw_case_board, draw_finale, draw_howto
from puzzlebook.puzzles.base import REGISTRY, Rect

# Odd pages are rectos (gutter on the left) and even pages versos, so check one of each.
PAGE_NUMBERS = (7, 8)


@pytest.fixture
def canvas():
    register_fonts(CONFIG)
    return Canvas(BytesIO(), invariant=1)


@pytest.mark.parametrize("page_number", PAGE_NUMBERS)
def test_every_motif_stays_inside_the_safe_area(canvas, page_number):
    geometry = page_geometry(CONFIG, page_number, 40)
    content = geometry.content
    top = content.y + content.height
    tab_bottom = draw_tab_heading(canvas, geometry, "Case 12: A Long Port Name")
    assert tab_bottom == top - 46  # the body starts where the plain heading's body started
    boxes = [
        draw_band_stamp(canvas, geometry, "CASE CLOSED"),
        draw_magnifier(canvas, content, content.x, content.y, 56),
        draw_fingerprint(canvas, content, content.x + content.width - 64, content.y, 64),
    ]
    for box in boxes:
        assert content.x - 0.01 <= box.x and box.x + box.width <= content.x + content.width + 0.01
        assert content.y - 0.01 <= box.y and box.y + box.height <= content.y + content.height + 0.01


def test_art_that_would_leave_the_safe_area_is_refused(canvas):
    content = page_geometry(CONFIG, 7, 40).content
    with pytest.raises(ValueError, match="safe area"):
        draw_magnifier(canvas, content, content.x - 1, content.y, 56)
    with pytest.raises(ValueError, match="safe area"):
        draw_stamp(canvas, content, "CASE CLOSED", content.x + content.width, content.y)
    geometry = page_geometry(CONFIG, 7, 40)
    narrow = replace(geometry, content=Rect(content.x, content.y, 40, content.height))
    with pytest.raises(ValueError, match="heading tab"):
        draw_tab_heading(canvas, narrow, "Hints")


def test_case_board_with_no_room_for_its_stamp_is_refused(canvas):
    geometry = page_geometry(CONFIG, 7, 40)
    short = Rect(geometry.content.x, geometry.content.y, 360, 150)
    crowded = replace(geometry, content=short)
    with pytest.raises(ValueError):
        draw_case_board(canvas, crowded, shape().mysteries[0], 1)


def test_story_pages_that_carry_icons_still_draw(canvas):
    geometry = page_geometry(CONFIG, 7, 40)
    draw_howto(canvas, geometry, 30, 28)  # raises if the icon would overlap the text
    draw_finale(canvas, geometry, shape(mysteries=6, per=10))  # sixty boxes, six rows


def test_a_story_book_carries_the_detective_pages_and_is_reproducible(story_session):  # noqa: F811
    session, book, folder = story_session
    data = book_spec(session, book, REGISTRY["wordsearch"].content_spec, RULES, [])
    first = build_interior(data, CONFIG, folder / "first.pdf")
    second = build_interior(data, CONFIG, folder / "second.pdf")
    assert first.read_bytes() == second.read_bytes()
    reader = PdfReader(first)
    assert len(reader.pages) == 38
    text = [page.extract_text() for page in reader.pages]
    assert "CONFIDENTIAL" in text[3]  # case board, page 4
    assert "OPEN CASE" in text[14]  # verdict, page 15
    assert "EVIDENCE" in text[28]  # hints, page 29
    assert "CASE CLOSED" in text[29]  # confession, page 30
    assert "Puzzle 1" in text[4] and "Final puzzle: letter" in text[4]
    sizes = set()

    def visit(string, current_matrix, text_matrix, font_dict, font_size):
        if string.strip():
            sizes.add(font_size * abs(text_matrix[0]))

    for page in reader.pages:
        page.extract_text(visitor_text=visit)
    assert min(sizes) >= CONFIG.kdp.fonts.min_pt
