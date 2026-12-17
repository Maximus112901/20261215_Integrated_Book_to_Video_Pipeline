"""Per-book trim and the large print type floor (ADR 0035)."""

import json
import math
import sqlite3
from io import BytesIO
from pathlib import Path

import pytest
from briefs import add_brief_to_file
from fastapi.testclient import TestClient
from pypdf import PdfReader
from sqlmodel import Session, select
from story_fixtures import (
    finale_reply,
    make_book,
    mystery_reply,
    narrative_finale_reply,
    narrative_mystery_reply,
    write_reply,
)
from test_migrations import make_v1

from puzzlebook.cli import main
from puzzlebook.compliance.pdf_facts import read_pdf
from puzzlebook.config import Config, load_config
from puzzlebook.content import book_spec, saved_cases, saved_items
from puzzlebook.core.books import book_config, book_content_spec, create_book
from puzzlebook.core.build import build_interior
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import plan_pages
from puzzlebook.core.models import Book, BookSpec, PuzzleContent
from puzzlebook.core.type_floor import FloorCanvas
from puzzlebook.listing import render_print_setup
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.web.app import create_app
from tests.demo_words import word_lists

CONFIG = load_config()
LARGE = CONFIG.for_book(None, True)
RULES = CONFIG.content.model_copy(update={"max_word_repeats": 5})
WORDSEARCH = REGISTRY["wordsearch"]
READING_FLOOR = 16
SMALL_FLOOR = 12


def raw_config(**layout_changes) -> dict:
    data = CONFIG.model_dump()
    data["layout"].update(layout_changes)
    return data


# --- config ---------------------------------------------------------------------------------


def test_a_book_with_no_trim_and_no_large_print_keeps_the_default_config():
    assert CONFIG.for_book(None, False) is CONFIG


def test_large_print_takes_its_trim_scale_floor_and_one_solution_a_page():
    layout = LARGE.layout
    assert (layout.trim_width_in, layout.trim_height_in) == (8.5, 11.0)
    assert layout.type_floor.reading_pt == READING_FLOOR
    assert layout.type_floor.small_pt == SMALL_FLOOR
    assert layout.solutions_per_page == 1
    assert layout.type_scale.body_pt >= READING_FLOOR
    assert CONFIG.layout.trim_width_in == 6.0  # the shared config is not changed


def test_an_unknown_trim_is_refused_with_the_known_ones_named():
    with pytest.raises(ValueError, match="Unknown trim '5x8'.*8.5x11"):
        CONFIG.for_book("5x8", False)


def test_a_trim_whose_margin_is_under_kdps_minimum_fails_on_load():
    trims = CONFIG.model_dump()["layout"]["trims"]
    trims["8.5x11"]["outside_margin_in"] = 0.2
    with pytest.raises(ValueError, match="trims.8.5x11.outside_margin_in is below"):
        Config.model_validate(raw_config(trims=trims))


def test_a_large_print_scale_under_the_floor_fails_on_load():
    rules = CONFIG.model_dump()["layout"]["large_print"]
    rules["scale"]["hint_pt"] = 12
    with pytest.raises(ValueError, match="hint_pt 12.0 is under 16"):
        Config.model_validate(raw_config(large_print=rules))
    rules["scale"]["hint_pt"] = 16
    rules["scale"]["beat_sizes_pt"] = [16, 9]
    with pytest.raises(ValueError, match=r"beat_sizes_pt\[1\]"):
        Config.model_validate(raw_config(large_print=rules))


# --- the book -------------------------------------------------------------------------------

GOOD = {
    "slug": "big",
    "title": "Big Words",
    "author": "A. Author",
    "theme": "Garden",
    "seed": 1,
    "puzzles": 6,
    "solutions_per_page": 4,
    "grid_size": 15,
    "min_grid_size": 4,
}


@pytest.fixture
def session(tmp_path):
    engine = open_db(tmp_path / "t.db")
    with Session(engine) as session:
        yield session
    engine.dispose()


def test_a_large_print_book_stores_its_trim_and_plans_one_solution_a_page(session):
    big = create_book(session, CONFIG, **GOOD, large_print=True)
    plain = create_book(session, CONFIG, **{**GOOD, "slug": "small"})
    assert (big.trim, big.large_print) == ("8.5x11", True)
    assert (plain.trim, plain.large_print) == (None, False)
    # 3 front pages + 1 back page + 6 puzzles + 6 solutions, against 2 solution pages when packed.
    assert (big.page_count, plain.page_count) == (16, 12)
    assert book_config(CONFIG, big).layout.trim_width_in == 8.5
    assert book_config(CONFIG, plain) is CONFIG


def test_an_unknown_trim_creates_nothing(session):
    with pytest.raises(ValueError, match="Unknown trim"):
        create_book(session, CONFIG, **GOOD, trim="5x8")
    assert session.exec(select(Book)).all() == []


def test_an_older_database_upgrades_with_a_default_trim_and_no_large_print(tmp_path):
    path = tmp_path / "old.db"
    make_v1(path)
    open_db(path).dispose()
    connection = sqlite3.connect(path)
    row = connection.execute("SELECT trim, large_print FROM book").fetchone()
    connection.close()
    assert row == (None, 0)


# --- the floor ------------------------------------------------------------------------------


def test_the_floor_canvas_refuses_reading_text_under_the_floor_but_not_a_page_number():
    canvas = FloorCanvas(BytesIO(), floor=LARGE.layout.type_floor)
    canvas.setFont("Helvetica", 15.9)
    with pytest.raises(ValueError, match="under the large print floor of 16 pt"):
        canvas.drawString(0, 0, "A hint")
    canvas.setFont("Helvetica", 12)
    with canvas.small_text():
        canvas.drawCentredString(0, 0, "7")
    with pytest.raises(ValueError, match="floor of 16 pt"):
        canvas.drawCentredString(0, 0, "7")
    canvas.setFont("Helvetica", 4)
    canvas.drawString(0, 0, "   ")  # blank text prints nothing, so it has no size to refuse


def letter_size(page) -> float:
    """The size of the grid letters: the only text drawn one character at a time."""
    sizes = []

    def visit(text, cm, tm, font_dict, font_size):
        if len(text.strip()) == 1 and text.strip().isalpha():
            sizes.append(font_size)

    page.extract_text(visitor_text=visit)
    return max(sizes)


def smallest_sizes(path) -> dict[int, float]:
    """The smallest printed size on each page, leaving out the page number itself."""
    reader = PdfReader(path)
    smallest: dict[int, float] = {}
    for number, page in enumerate(reader.pages, start=1):

        def visit(text, cm, tm, font_dict, font_size, number=number):
            if text.strip() and text.strip() != str(number):
                # The length of the matrix's y axis, so a tilted stamp still reads at its own size.
                size = font_size * math.hypot(tm[2], tm[3]) * math.hypot(cm[2], cm[3])
                smallest[number] = min(smallest.get(number, size), size)

        page.extract_text(visitor_text=visit)
    return smallest


def test_a_large_print_word_search_builds_at_the_new_trim_with_no_small_reading_text(tmp_path):
    book = BookSpec(
        title="Big Words",
        author="A. Author",
        seed=3,
        page_count=12,
        puzzles=[
            PuzzleContent(subtheme=f"Set {index}", words=words)
            for index, words in enumerate(word_lists(4), start=1)
        ],
    )
    path = build_interior(book, LARGE, tmp_path / "big.pdf")
    reader = PdfReader(path)
    assert len(reader.pages) == 12
    for page in reader.pages:
        assert float(page.mediabox.width) / 72 == pytest.approx(8.625)
        assert float(page.mediabox.height) / 72 == pytest.approx(11.25)
    plan = plan_pages(4, 1, 12)
    assert sum(page.kind == "solutions" for page in plan) == 4  # one solution on each page
    sizes = smallest_sizes(path)
    for page in plan:
        # The copyright line is the one text block with the lower floor.
        floor = SMALL_FLOOR if page.kind == "copyright" else READING_FLOOR
        assert sizes[page.number] >= floor - 0.01, (page.kind, sizes[page.number])
    again = build_interior(book, LARGE, tmp_path / "again.pdf")
    assert again.read_bytes() == path.read_bytes()  # NFR-2


def test_a_book_that_cannot_hold_the_floor_is_refused_not_shrunk(tmp_path):
    tight = LARGE.model_copy(
        update={
            "layout": LARGE.layout.model_copy(
                update={
                    "trim_width_in": 3.0,  # 15 letters across 2 in cannot reach 16 pt
                    "outside_margin_in": 0.5,
                    "gutter_margin_in": 0.5,
                }
            )
        }
    )
    book = BookSpec(
        title="T",
        author="A",
        seed=1,
        page_count=12,
        puzzles=[PuzzleContent(subtheme="S", words=word_lists(1)[0])],
    )
    with pytest.raises(ValueError, match="pt, under the 16"):
        build_interior(book, tight, tmp_path / "tight.pdf")


# --- a large print story book ---------------------------------------------------------------


# The plain pack, and the narrative one with openings, beats, reveals and a desk scene.
PACKS = {
    "cruise.v1": (finale_reply, mystery_reply),
    "cruise.v3": (narrative_finale_reply, narrative_mystery_reply),
}


@pytest.fixture(params=PACKS)
def story_book(request, tmp_path):
    finale, mystery = PACKS[request.param]
    database = make_book(tmp_path, "--large-print")
    replies = {"finale": finale(), "1": mystery(), "2": mystery("Rome", 5)}
    commands = [("set-story", "--pack", request.param)]
    for part, reply in replies.items():
        path = write_reply(tmp_path, f"reply{part}.json", reply)
        commands.append(
            ("save-cases", "--chatbot", "Claude Code (test)", "--part", part, "--file", str(path))
        )
    for command, *rest in commands:
        assert main(["--db", str(database), command, "--book", "cruise", *rest]) == 0
    engine = open_db(database)
    with Session(engine) as session:
        yield session, session.exec(select(Book).where(Book.slug == "cruise")).one(), tmp_path
    engine.dispose()


def test_a_large_print_story_book_gives_hints_their_own_pages_and_keeps_the_floor(story_book):
    session, book, folder = story_book
    assert book.large_print and book.trim == "8.5x11"
    config = book_config(CONFIG, book)
    spec = book_content_spec(CONFIG, book, WORDSEARCH.content_spec)
    data = book_spec(session, book, spec, RULES, [], config)
    assert data.story.hints_per_page == 1  # one case a page, so the page count follows
    kinds = [page.kind for page in plan_pages(20, 1, data.page_count, data.story)]
    assert kinds.count("hints") == 2 and kinds.count("solutions") == 20
    if book.story_pack == "cruise.v3":
        assert kinds.count("reveals") == 2  # one case on each reveal page
    path = build_interior(data, config, folder / "story.pdf")
    reader = PdfReader(path)
    assert len(reader.pages) == data.page_count
    sizes = smallest_sizes(path)
    for page in plan_pages(20, 1, data.page_count, data.story):
        floor = SMALL_FLOOR if page.kind == "copyright" else READING_FLOOR
        assert sizes[page.number] >= floor - 0.01, (page.kind, sizes[page.number])
    # The framed grid: every puzzle page of one mystery prints its letters at one size.
    for mystery in data.story.mysteries:
        grids = {
            round(letter_size(reader.pages[page.number - 1]), 2)
            for page in plan_pages(20, 1, data.page_count, data.story)
            if page.kind == "puzzle"
            and mystery.first_puzzle <= page.puzzle_indexes[0]
            and page.puzzle_indexes[0] < mystery.first_puzzle + mystery.puzzle_count
        }
        assert len(grids) == 1 and grids.pop() >= READING_FLOOR
    thinnest = min(page.min_line_pt for page in read_pdf(path) if page.min_line_pt is not None)
    assert thinnest >= CONFIG.kdp.preflight.min_line_pt - 0.01
    assert saved_items(session, book.id) and saved_cases(session, book.id)


# --- the listing text -----------------------------------------------------------------------


def test_the_print_settings_say_large_print_and_name_the_floor_as_our_own_choice():
    large = render_print_setup(LARGE, 100, "A. Author")
    assert "| Trim size | 8.5 x 11 in" in large
    assert "| Large print | Yes |" in large
    assert "our own choice, not a KDP rule" in large
    plain = render_print_setup(CONFIG, 100, "A. Author")
    assert "| Large print | No |" in plain


# --- the CLI, the export and the cover ------------------------------------------------------

REPLY = Path(__file__).parent / "fixtures" / "replies" / "valid.txt"
NEW_BOOK = ["new-book", "--slug", "garden", "--title", "Garden Word Search", "--author", "A"]


def test_only_a_large_print_book_takes_fewer_words_a_puzzle(session):
    big = create_book(session, CONFIG, **GOOD, large_print=True)
    plain = create_book(session, CONFIG, **{**GOOD, "slug": "small"})
    assert book_content_spec(CONFIG, big, WORDSEARCH.content_spec).per_puzzle == 12
    assert book_content_spec(CONFIG, plain, WORDSEARCH.content_spec).per_puzzle == 15


def test_new_book_takes_large_print_and_status_names_the_trim(tmp_path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    assert main([*db, *NEW_BOOK, "--theme", "Garden", "--seed", "1", "--large-print"]) == 0
    assert "(large print)" in capsys.readouterr().out
    assert main([*db, "status", "--book", "garden"]) == 0
    assert "Trim: large print, 8.5 x 11 in" in capsys.readouterr().out


def test_new_book_refuses_an_unknown_trim_and_creates_no_book(tmp_path, capsys):
    db = ["--db", str(tmp_path / "t.db")]
    assert main([*db, *NEW_BOOK, "--theme", "Garden", "--seed", "1", "--trim", "5x8"]) == 1
    assert "Unknown trim '5x8'" in capsys.readouterr().err
    assert main([*db, "status", "--book", "garden"]) == 1  # nothing was saved


def test_a_large_print_export_uses_the_book_trim_for_every_file(tmp_path):
    db = ["--db", str(tmp_path / "t.db")]
    big = ["new-book", "--slug", "big", "--title", "Garden Large Print", "--author", "A"]
    assert (
        main([*db, *big, "--theme", "Garden", "--seed", "1", "--puzzles", "2", "--large-print"])
        == 0
    )
    add_brief_to_file(tmp_path / "t.db", "big")
    paste = ["save-reply", "--book", "big", "--chatbot", "Bot", "--file", str(REPLY)]
    assert main([*db, *paste, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    folder = tmp_path / "out"
    command = ["export", "--book", "big", "--renderer", "reportlab", "--template", "band"]
    keyword = ["--keyword", "Garden", "--related", "Plants", "--related", "Flowers"]
    assert main([*db, *command, *keyword, "--out", str(folder)]) == 0

    interior = PdfReader(folder / "interior.pdf")
    # 4 fixed + 2 puzzles + 2 solutions: one solution a page, not two packed together.
    assert len(interior.pages) == 8
    assert float(interior.pages[0].mediabox.width) / 72 == pytest.approx(8.625)
    cover = PdfReader(folder / "cover.pdf").pages[0]
    expected = cover_geometry(LARGE, 8)
    assert float(cover.mediabox.width) == pytest.approx(expected.width, abs=0.5)
    assert float(cover.mediabox.height) == pytest.approx(11.25 * 72, abs=0.5)
    book = json.loads((folder / "book.json").read_text(encoding="utf-8"))
    assert book["book"]["trim"] == "8.5x11" and book["book"]["large_print"] is True
    assert book["layout"]["trim_width_in"] == 8.5
    listing = (folder / "listing.md").read_text(encoding="utf-8")
    assert "| Trim size | 8.5 x 11 in" in listing and "| Large print | Yes |" in listing


def test_the_web_page_shows_the_trim_and_builds_a_large_print_book(tmp_path):
    db = tmp_path / "t.db"
    big = ["new-book", "--slug", "big", "--title", "Garden Large Print", "--author", "A"]
    assert (
        main(
            [
                "--db",
                str(db),
                *big,
                "--theme",
                "Garden",
                "--seed",
                "1",
                "--puzzles",
                "2",
                "--large-print",
            ]
        )
        == 0
    )
    add_brief_to_file(db, "big")
    paste = ["save-reply", "--book", "big", "--chatbot", "Bot", "--file", str(REPLY)]
    assert main(["--db", str(db), *paste, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    base = "http://127.0.0.1:8000"
    web = TestClient(
        create_app(CONFIG, db, tmp_path / "out"), base_url=base, headers={"origin": base}
    )

    fields = {
        "cover": "reportlab:band",
        "palette": "navy",
        "keyword": "Garden",
        "related": "Plants\nFlowers",
    }
    exported = web.post("/books/big/export", data=fields).text
    assert "Exported." in exported
    assert "trim 8.5 x 11 in, large print" in exported  # the upload checklist
    built = PdfReader(tmp_path / "out" / "big" / "interior.pdf")
    assert len(built.pages) == 8  # one solution a page
    assert float(built.pages[0].mediabox.width) / 72 == pytest.approx(8.625)
    assert web.get("/books/big").status_code == 200
