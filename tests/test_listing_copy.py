"""The listing description and its headline and hook door (B1)."""

import json

import pytest
from sqlmodel import Session, select
from story_fixtures import make_book
from test_listing import RULES as LISTING_RULES
from test_listing import _book, _story_book
from test_story_pages import RULES

from puzzlebook.cli import main
from puzzlebook.compliance import book_disclosure
from puzzlebook.content import (
    HumanOnlyBook,
    listing_copy_prompt,
    save_listing_copy_reply,
    saved_listing_copy,
)
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.listing import ListingCopy, build_description

BANNED = LISTING_RULES.description_banned_words
WRITER = "Claude Code (test)"
STORY = _story_book(mysteries=3, puzzles_each=2)  # 6 puzzles, 3 mysteries, 90 pages


def reply(headline="Three haunted mysteries, one final puzzle", hook="Start with the first clue."):
    return json.dumps({"headline": headline, "hook": hook})


@pytest.fixture
def session(tmp_path):
    engine = open_db(make_book(tmp_path))
    with Session(engine) as session:
        yield session
    engine.dispose()


def _book_row(session: Session) -> Book:
    return session.exec(select(Book).where(Book.slug == "cruise")).one()


def _save(session: Session, raw: str, data=STORY):
    return save_listing_copy_reply(
        session, _book_row(session), data, 15, raw, WRITER, RULES, BANNED, []
    )


def test_the_description_uses_only_listed_tags_and_the_books_own_numbers():
    html = build_description(
        STORY, 15, "Camping", ListingCopy("Three mysteries", "Begin."), LISTING_RULES
    )
    assert html.startswith("<p><b>THREE MYSTERIES</b></p>")
    assert "<p>Begin.</p>" in html
    assert "<li><b>6 word search puzzles</b></li><li><b>15 x 15 grids</b></li>" in html
    assert "<li><b>3 mysteries to solve, plus a final puzzle</b></li>" in html
    assert "<li><b>90 pages</b></li>" in html
    assert len(html) <= LISTING_RULES.description_max_chars


def test_without_saved_copy_the_headline_is_a_plain_template_line():
    html = build_description(_book(puzzles=4), 15, "Camping", None, LISTING_RULES)
    assert html.startswith("<p><b>4 CAMPING WORD SEARCH PUZZLES</b></p>")
    assert "THEMES INCLUDE" in html and "<li>Set 1</li>" in html


@pytest.mark.parametrize("text", ["a < b", "x > y"])
def test_an_angle_bracket_in_the_text_is_refused(text):
    with pytest.raises(ValueError, match="< or >"):
        build_description(STORY, 15, "Camping", ListingCopy(text, "Begin."), LISTING_RULES)


def test_a_tag_that_is_not_on_the_allowed_list_is_refused():
    rules = LISTING_RULES.model_copy(update={"description_allowed_tags": ["p", "b"]})
    with pytest.raises(ValueError, match="tags KDP does not list: li, ul"):
        build_description(STORY, 15, "Camping", None, rules)


def test_a_description_over_the_limit_is_refused():
    rules = LISTING_RULES.model_copy(update={"description_max_chars": 100})
    with pytest.raises(ValueError, match="KDP allows 100"):
        build_description(STORY, 15, "Camping", None, rules)


def test_the_prompt_holds_the_facts_and_no_owner_detail(session):
    book = _book_row(session)
    prompt = listing_copy_prompt(book, STORY, 15)
    assert prompt.template_id == "listing-copy.v1"
    assert (
        "Mysteries to solve: 3" in prompt.text and "Settings: Lisbon, Kotor, Bergen" in prompt.text
    )
    assert book.author not in prompt.text and book.title not in prompt.text


def test_a_good_reply_saves_the_copy_with_an_llm_event_and_a_text_yes(session):
    check = _save(session, reply())
    book = _book_row(session)
    assert check.errors == []
    item = saved_listing_copy(session, book.id)
    assert item.value == {
        "headline": "Three haunted mysteries, one final puzzle",
        "hook": "Start with the first clue.",
    }
    event = session.exec(
        select(ProvenanceEvent).where(ProvenanceEvent.content_item_id == item.id)
    ).one()
    assert (event.source, event.model, event.template_id) == ("llm", WRITER, "listing-copy.v1")
    assert "Listing copy 1 (first draft: llm)" in book_disclosure(session, book.id)["text"].evidence


def test_a_later_reply_replaces_the_copy_but_the_first_stays_in_provenance(session):
    _save(session, reply())
    _save(session, reply(headline="Solve three cases"))
    book = _book_row(session)
    assert saved_listing_copy(session, book.id).value["headline"] == "Solve three cases"
    assert len(session.exec(select(ProvenanceEvent)).all()) >= 2


@pytest.mark.parametrize(
    "raw, message",
    [
        (reply(headline="Seven haunted mysteries"), "'Seven', which is not a count"),
        (reply(headline="6 haunted mysteries"), "holds a digit"),
        (reply(hook="Begin \U0001f47b now."), "emoji or a symbol"),
        (reply(hook="Visit www.example.com"), "which KDP does not accept"),
        (reply(hook="The best puzzles."), "'best', which a KDP description"),
        (reply(hook="<b>Begin</b>"), "< or >"),
        (reply(hook="x" * 300), "the limit is 240"),
        (reply(headline=""), "headline is empty"),
        ('{"headline": "A", "hook": "B", "extra": "C"}', "not in the requested shape"),
        ("not json", "JSON"),
    ],
)
def test_a_bad_reply_is_refused_and_nothing_is_saved(session, raw, message):
    check = _save(session, raw)
    assert check.copy is None and message in " ".join(check.errors)
    assert saved_listing_copy(session, _book_row(session).id) is None


def test_a_screened_word_is_refused(session):
    def screen(entry):
        return "is on the trademark list" if entry.grid == "ACME" else None

    check = save_listing_copy_reply(
        session,
        _book_row(session),
        STORY,
        15,
        reply(hook="Acme clues."),
        WRITER,
        RULES,
        BANNED,
        [screen],
    )
    assert check.copy is None and "trademark" in " ".join(check.errors)


def test_a_human_only_book_gets_no_prompt_and_takes_no_reply(session):
    book = _book_row(session)
    book.human_only = True
    session.add(book)
    session.commit()
    with pytest.raises(HumanOnlyBook):
        listing_copy_prompt(book, STORY, 15)
    with pytest.raises(HumanOnlyBook):
        _save(session, reply())
    assert saved_listing_copy(session, book.id) is None


def test_the_commands_save_the_copy_and_the_listing_shows_it(tmp_path, capsys):
    database = make_book(tmp_path, puzzles=2)
    base = ["--db", str(database)]
    assert main([*base, "listing-prompt", "--book", "cruise"]) == 0
    file = tmp_path / "copy.json"
    file.write_text(reply(headline="Two camp puzzles", hook="Find every word."), "utf-8")
    assert (
        main(
            [
                *base,
                "save-listing-copy",
                "--book",
                "cruise",
                "--file",
                str(file),
                "--chatbot",
                WRITER,
            ]
        )
        == 0
    )
    capsys.readouterr()
    assert (
        main(
            [
                *base,
                "listing",
                "--book",
                "cruise",
                "--keyword",
                "Cruise",
                "--related",
                "Ships",
                "--related",
                "Ports",
            ]
        )
        == 0
    )
    out = capsys.readouterr().out
    assert "written by a chatbot" in out
    assert "<p><b>TWO CAMP PUZZLES</b></p>" in out and "<p>Find every word.</p>" in out
