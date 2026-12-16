"""The pages a story book adds (ADR 0019, item 5): plan, boxes, built PDF and export."""

import hashlib
import json
from io import BytesIO

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from sqlmodel import Session, select
from story_fixtures import PHRASE, finale_reply, make_book, mystery_reply

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.content import book_spec, saved_cases, saved_items
from puzzlebook.content.story_book import story_content
from puzzlebook.core.build import build_interior
from puzzlebook.core.db import open_db
from puzzlebook.core.layout import page_geometry, plan_pages
from puzzlebook.core.models import Book
from puzzlebook.core.pdf import register_fonts
from puzzlebook.core.story_pages import draw_hints
from puzzlebook.core.story_shape import StoryMystery, StoryShape, printed_page_count
from puzzlebook.export import CoverChoice, export_book
from puzzlebook.listing import ListingInputs
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.puzzles.casefile import clue_letters
from puzzlebook.stage import EXPORT_CURRENT, EXPORT_STALE, book_stage
from puzzlebook.story import phrase_letters

CONFIG = load_config()
# The fixture's twenty lists share words more often than the repeat cap allows.
RULES = CONFIG.content.model_copy(update={"max_word_repeats": 5})
SOLUTIONS = REGISTRY["wordsearch"].solutions_per_page


def shape(mysteries: int = 2, per: int = 10, hint: str = "A hint.") -> StoryShape:
    count = mysteries * per
    return StoryShape(
        mysteries=[
            StoryMystery(
                port=f"Port {number}",
                suspects=["A"] * 5,
                places=["B"] * 5,
                items=["C"] * 5,
                hints=[hint] * 3,
                first_puzzle=number * per,
                puzzle_count=per,
            )
            for number in range(mysteries)
        ],
        boxes=[(1, box) for box in range(1, count + 1)],
        phrase="X" * count,
        confession="Done.",
    )


@pytest.fixture
def story_session(tmp_path):
    database = make_book(tmp_path)
    replies = {"finale": finale_reply(), "1": mystery_reply(), "2": mystery_reply("Rome", 5)}
    arguments = [("set-story", "--pack", "cruise.v1")]
    for part, reply in replies.items():
        path = tmp_path / f"reply{part}.json"
        path.write_text(json.dumps(reply), encoding="utf-8")
        arguments.append(("save-cases", "--chatbot", "Claude Code (test)", "--part", part))
        arguments[-1] += ("--file", str(path))
    for command, *rest in arguments:
        assert main(["--db", str(database), command, "--book", "cruise", *rest]) == 0
    engine = open_db(database)
    with Session(engine) as session:
        yield session, session.exec(select(Book).where(Book.slug == "cruise")).one(), tmp_path
    engine.dispose()


def test_story_plan_puts_a_board_before_and_a_verdict_after_each_mystery():
    story = shape()
    pages = plan_pages(20, SOLUTIONS, 38, story)
    kinds = [page.kind for page in pages]
    board = ["case_board", *["puzzle"] * 10, "verdict"]
    assert kinds == (
        ["title", "copyright", "howto"]
        + board * 2
        + ["finale", "hints", "confession"]
        + ["solutions"] * 5
        + ["notes"] * 2
        + ["back"]
    )
    assert [page.number for page in pages] == list(range(1, 39))
    assert pages[3].mysteries == (0,) and pages[15].mysteries == (1,)
    assert [page.puzzle_indexes[0] for page in pages if page.kind == "puzzle"] == list(range(20))


def test_story_plan_refuses_what_does_not_fit_or_add_up():
    with pytest.raises(ValueError, match="need 36 pages"):
        plan_pages(20, SOLUTIONS, 30, shape())
    with pytest.raises(ValueError, match="do not add up"):
        plan_pages(19, SOLUTIONS, 38, shape())
    assert printed_page_count(30, shape()) == 38  # 30 + 7 story pages = 37, rounded up to even
    assert printed_page_count(30, None) == 30


def test_worst_case_hints_still_fit_on_one_page():
    register_fonts(CONFIG)
    widest = "W" + "m" * 8 + " "  # wide letters, so the line breaks come early
    story = shape(hint=(widest * 30)[:240])
    canvas = Canvas(BytesIO(), invariant=1)
    draw_hints(canvas, page_geometry(CONFIG, 7, 40), story, (0, 1))  # raises when it overflows


def test_each_puzzle_gets_its_own_box_with_a_letter_from_its_own_clue(story_session):
    session, book, _ = story_session
    items = saved_items(session, book.id)
    puzzles, story = story_content(book, items, saved_cases(session, book.id))
    letters = phrase_letters(PHRASE)
    assert sorted(box for _, box in story.boxes) == list(range(1, 21))
    for puzzle, (position, box) in zip(puzzles, story.boxes, strict=True):
        assert clue_letters(puzzle.clue)[position - 1] == letters[box - 1]
    again = story_content(book, items, saved_cases(session, book.id))[1]
    assert again.boxes == story.boxes  # the same seed gives the same boxes


def test_a_story_book_builds_with_its_pages_in_place(story_session):
    session, book, folder = story_session
    data = book_spec(session, book, REGISTRY["wordsearch"].content_spec, RULES, [])
    assert data.type_id == "casefile" and data.page_count == 38 and book.page_count == 30
    path = build_interior(data, CONFIG, folder / "interior.pdf")
    reader = PdfReader(path)
    assert len(reader.pages) == 38
    for page in reader.pages:
        assert float(page.mediabox.width) / 72 == pytest.approx(6.125)
        assert float(page.mediabox.height) / 72 == pytest.approx(9.25)
    text = [page.extract_text() for page in reader.pages]
    assert "Case 1: Lisbon" in text[3] and "Final puzzle: letter" in text[4]
    assert "Case 2: Rome" in text[15] and "Verdict" in text[14]
    assert "The Final Puzzle" in text[27] and "Hints" in text[28]
    assert "THE CAPTAIN HID THE ROPE" in text[29]
    assert "Missing word" in text[30]  # the solutions still circle the clue
    again = build_interior(data, CONFIG, folder / "again.pdf")
    assert again.read_bytes() == path.read_bytes()  # NFR-2: the same book, the same bytes


def test_a_pack_with_pages_prints_its_wording_and_the_same_page_count(story_session):
    session, book, folder = story_session
    book.story_pack = "cruise.v3"  # the replies are valid for any pack with the same clue grammar
    session.add(book)
    session.commit()
    data = book_spec(session, book, REGISTRY["wordsearch"].content_spec, RULES, [])
    reader = PdfReader(build_interior(data, CONFIG, folder / "v3.pdf"))
    text = [page.extract_text() for page in reader.pages]
    assert len(text) == 38 and "Welcome Aboard" in text[2] and "Hints from the Deck" in text[28]
    assert "How to Play" not in text[2] and "Case 1: Lisbon" in text[3]  # unlisted fields: built-in


# Pinned before the page wording moved into the pack (ADR 0021, step 9b): a book on a pack with no
# [pages] section must print the same bytes. Update only when story pages are meant to change.
STORY_BOOK_SHA256 = "d9d87e411d24de6f1bb012197d94e12b52dc48c1ec1b5c2e0e19d2f09315e58d"


def test_story_interior_bytes_are_unchanged_for_a_pack_without_pages(story_session):
    session, book, folder = story_session
    data = book_spec(session, book, REGISTRY["wordsearch"].content_spec, RULES, [])
    path = build_interior(data, CONFIG, folder / "golden.pdf")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == STORY_BOOK_SHA256


def test_export_records_the_story_and_goes_stale_when_a_case_changes(story_session):
    session, book, folder = story_session
    out = folder / "out"
    exported = export_book(
        session,
        book,
        CONFIG,
        REGISTRY["wordsearch"].content_spec,
        RULES,
        [],
        SOLUTIONS,
        CoverChoice(template="band", palette="navy", renderer="reportlab"),
        ListingInputs("Cruise", ["Mystery", "Ship"], []),
        out,
        folder,
    )
    assert exported.paths
    record = json.loads((out / "book.json").read_text(encoding="utf-8"))
    assert record["story"]["pack"] == "cruise.v1" and record["story"]["printed_pages"] == 38
    assert record["book"]["page_count"] == 30
    provenance = json.loads((out / "provenance.json").read_text(encoding="utf-8"))
    assert "final_puzzle_seed" in provenance["algorithm"]
    assert len(PdfReader(out / "cover.pdf").pages) == 1

    stage = book_stage(session, book, CONFIG, SOLUTIONS, out, folder)
    assert stage.name == "ready to upload" and stage.export == EXPORT_CURRENT

    case = saved_cases(session, book.id)[1]
    case.value = {**case.value, "hints": ["Changed."] * 3}
    session.add(case)
    session.commit()
    stage = book_stage(session, book, CONFIG, SOLUTIONS, out, folder)
    assert stage.name == "ready to export" and stage.export == EXPORT_STALE
