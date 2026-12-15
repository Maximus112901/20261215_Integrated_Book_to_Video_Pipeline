"""The pages ADR 0021 adds to a story book: prologue, openings, beats, reveals, epilogue."""

from io import BytesIO

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from sqlmodel import Session, select
from story_fixtures import make_book, narrative_finale_reply, narrative_mystery_reply, write_reply
from test_story_pages import CONFIG, RULES, shape

from puzzlebook.cli import main
from puzzlebook.content import book_spec, saved_cases, saved_items
from puzzlebook.content.story_book import story_content
from puzzlebook.core.build import build_interior
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import page_geometry, plan_pages
from puzzlebook.core.models import Book
from puzzlebook.core.pdf import register_fonts
from puzzlebook.core.scene.svg_art import parse_art
from puzzlebook.core.story_pages import (
    PICTURE_MAX_PT,
    PICTURE_MIN_PT,
    draw_confession,
    draw_opening,
    draw_prologue,
    draw_reveals,
    fit_beat,
)
from puzzlebook.core.story_shape import StoryShape, printed_page_count, story_page_count
from puzzlebook.puzzles.base import REGISTRY

SOLUTIONS = REGISTRY["wordsearch"].solutions_per_page
WIDEST = ("W" + "m" * 8 + " ") * 60


def narrative_shape(**changes) -> StoryShape:
    plain = shape()
    mysteries = [
        mystery.model_copy(
            update={"opening": WIDEST[:400], "beats": [WIDEST[:140]] * 10, "reveal": WIDEST[:500]}
        )
        for mystery in plain.mysteries
    ]
    update = {
        "mysteries": mysteries,
        "detective": "Inspector Rose",
        "prologue": WIDEST[:600],
        "epilogue": WIDEST[:500],
    } | changes
    return plain.model_copy(update=update)


def test_narrative_adds_a_prologue_an_opening_per_case_and_the_reveals():
    assert story_page_count(shape()) == 7
    assert story_page_count(narrative_shape()) == 7 + 1 + 2 + 1
    assert story_page_count(narrative_shape(prologue=None)) == 10
    assert printed_page_count(30, narrative_shape()) == 42  # 30 + 11 story pages, even


def test_the_plan_puts_the_narrative_pages_in_order():
    kinds = [page.kind for page in plan_pages(20, SOLUTIONS, 42, narrative_shape())]
    case = ["opening", "case_board", *["puzzle"] * 10, "verdict"]
    assert kinds[:4] == ["title", "copyright", "howto", "prologue"]
    assert kinds[4:] == (
        case * 2
        + ["finale", "hints", "reveals", "confession"]
        + ["solutions"] * 5
        + ["notes"] * 2
        + ["back"]
    )


def test_worst_case_narrative_text_fits_its_page():
    register_fonts(CONFIG)
    story = narrative_shape()
    geometry = page_geometry(CONFIG, 7, 100)
    canvas = Canvas(BytesIO(), invariant=1)
    draw_prologue(canvas, geometry, story)  # each raises when it overflows
    draw_opening(canvas, geometry, story.mysteries[0], 1, story.wording)
    draw_reveals(canvas, geometry, story, (0, 1))
    draw_confession(canvas, geometry, story.model_copy(update={"phrase": "X" * 120}))
    size, lines = fit_beat(WIDEST[:140], geometry.content.width)
    assert size >= 7 and len(lines) <= 3


def test_a_beat_that_needs_more_than_three_small_lines_is_refused():
    register_fonts(CONFIG)
    with pytest.raises(ValueError, match="does not fit"):
        fit_beat(WIDEST[:400], page_geometry(CONFIG, 7, 100).content.width)


def test_a_case_picture_sits_centred_under_the_opening_or_the_page_is_refused():
    register_fonts(CONFIG)
    story = narrative_shape()
    geometry = page_geometry(CONFIG, 7, 100)
    picture = parse_art(
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
        '<path d="M0 0 L40 0 L40 20 Z" fill="#000000"/></svg>'
    )

    def draw(opening: str):
        mystery = story.mysteries[0].model_copy(update={"opening": opening})
        canvas = Canvas(BytesIO(), invariant=1)
        return draw_opening(canvas, geometry, mystery, 1, story.wording, picture)

    text, placed = draw(WIDEST[:400])  # the longest opening a pack allows still leaves room
    assert PICTURE_MIN_PT <= placed.width <= PICTURE_MAX_PT
    assert placed.height == pytest.approx(placed.width / 2)
    assert placed.x + placed.width / 2 == pytest.approx(geometry.center_x)
    assert geometry.content.y <= placed.y and placed.y + placed.height < text.y
    with pytest.raises(ValueError, match="room for its picture"):
        draw((WIDEST * 2)[:1200])  # the text fits, the picture no longer does


def _save_narrative_book(tmp_path):
    database = make_book(tmp_path)
    replies = {
        "finale": narrative_finale_reply(),
        "1": narrative_mystery_reply(),
        "2": narrative_mystery_reply("Rome", 5),
    }
    arguments = [("set-story", "--pack", "cruise.v3")]
    for part, reply in replies.items():
        path = write_reply(tmp_path, f"reply{part}.json", reply)
        arguments.append(
            ("save-cases", "--chatbot", "Claude Code (test)", "--part", part, "--file", str(path))
        )
    for command, *rest in arguments:
        assert main(["--db", str(database), command, "--book", "cruise", *rest]) == 0
    return database


def test_each_puzzle_gets_the_prop_tags_of_the_names_its_clue_uses(tmp_path):
    engine = open_db(_save_narrative_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        items = saved_items(session, book.id)
        story = story_content(book, items, saved_cases(session, book.id))[1]
        cases = {case.position: case.value for case in saved_cases(session, book.id)}
    engine.dispose()
    tags = {"Galley": "kitchen", "Library": "books", "Ballroom": "dance", "Casino": "cards"}
    tags |= {"Bridge": "helm", "Rope": "rope", "Wrench": "tool", "Trophy": "trophy"}
    for number, mystery in enumerate(story.mysteries, start=1):
        expected = [
            list(dict.fromkeys(tags[name] for name in clue["names"] if name in tags))
            for clue in cases[number]["clues"]
        ]
        assert mystery.puzzle_tags == expected
    assert any(story.mysteries[0].puzzle_tags)  # the fixture's clues do name tagged things
    # Candlestick and Umbrella are "plain", and a suspect has no tag: neither ever appears.
    assert not {"plain", "Purser"} & {tag for row in story.mysteries[0].puzzle_tags for tag in row}


def test_a_narrative_book_prints_every_narrative_page(tmp_path):
    database = _save_narrative_book(tmp_path)
    engine = open_db(database)
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        data = book_spec(session, book, REGISTRY["wordsearch"].content_spec, RULES, [])
    engine.dispose()
    assert data.page_count == 42
    path = build_interior(data, CONFIG, tmp_path / "narrative.pdf")
    reader = PdfReader(path)
    assert len(reader.pages) == 42
    text = [page.extract_text() for page in reader.pages]
    assert "Prologue" in text[3] and "Inspector Rose" in text[3]
    assert "Case 1: How It Began" in text[4] and "docks at dawn" in text[4]
    assert "Case 1: Lisbon" in text[5]
    assert "Something is noticed" in text[6]  # the first puzzle's beat
    assert "Case Closed: What Happened" in text[32] and "side by side" in text[32]
    assert "Epilogue" in text[33] and "sails home" in text[33]
    assert build_interior(data, CONFIG, tmp_path / "again.pdf").read_bytes() == path.read_bytes()
