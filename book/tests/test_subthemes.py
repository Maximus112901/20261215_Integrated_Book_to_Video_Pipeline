import json
from pathlib import Path

import pytest
from briefs import VOCABULARY, add_brief
from sqlmodel import Session, select

from puzzlebook.compliance import book_disclosure, name_origins
from puzzlebook.config import load_config
from puzzlebook.content import (
    HumanOnlyBook,
    check_subthemes,
    load_screens,
    name_event_for,
    parse_subthemes_reply,
    render_subthemes_prompt,
    save_reply,
    save_subthemes,
    save_typed_list,
    saved_items,
    suggested_names,
    used_names,
)
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, NameEvent
from puzzlebook.puzzles.base import ContentSpec

FIXTURES = Path(__file__).parent / "fixtures" / "names"
ROOT = Path(__file__).resolve().parent.parent
RULES = load_config().content
SCREENS = load_screens(ROOT, RULES)
SPEC = ContentSpec(kind="words", per_puzzle=15, min_len=4, max_len=12)
CAMPING = (
    "APPLE PEAR PLUM CHERRY GRAPE LEMON MANGO PEACH MELON BERRY LIME GUAVA PAPAYA APRICOT KIWI"
)


@pytest.fixture
def session(tmp_path):
    with Session(open_db(tmp_path / "t.db")) as session:
        yield session


def make_book(session, human_only=False, brief=True) -> Book:
    book = Book(slug="camp", title="T", author="A", theme="Camping", seed=1, page_count=24)
    book.human_only = human_only
    session.add(book)
    session.commit()
    if brief:
        add_brief(session, book)
    return book


def fixture(name: str) -> str:
    return (FIXTURES / f"{name}.txt").read_text(encoding="utf-8")


def parse(name: str, count=4, taken=frozenset()):
    return parse_subthemes_reply(fixture(name), count, set(taken), RULES, SCREENS)


def test_prompt_holds_theme_count_and_names_to_avoid_only(session):
    book = make_book(session)
    prompt = render_subthemes_prompt(
        book, 3, ["Tent Gear", "Night Sky"], RULES, reference=VOCABULARY
    )
    assert "Theme: Camping" in prompt.text and "Suggest 3 sub-themes" in prompt.text
    assert "- Tent Gear" in prompt.text and "- Night Sky" in prompt.text
    assert prompt.template_id == "subthemes.v3" and "trowel, compost" in prompt.text
    assert "- (none yet)" in render_subthemes_prompt(book, 3, [], RULES, reference=VOCABULARY).text
    assert "story book" not in prompt.text and "$" not in prompt.text


@pytest.mark.parametrize(
    ("pack_id", "has_setting"), [(None, False), ("cruise.v1", False), ("cruise.v2", True)]
)
def test_prompt_carries_the_story_setting_only_when_the_pack_has_one(session, pack_id, has_setting):
    book = make_book(session)
    book.story_pack = pack_id
    text = render_subthemes_prompt(book, 3, [], RULES, reference=VOCABULARY).text
    line = "set on a cruise ship and its ports of call. Every sub-theme must fit that setting"
    assert (line in text) is has_setting
    assert "Theme: Camping" in text and "Suggest 3 sub-themes" in text


@pytest.mark.parametrize("count", [0, RULES.max_names_per_prompt + 1])
def test_prompt_refuses_a_bad_count(session, count):
    with pytest.raises(ValueError):
        render_subthemes_prompt(make_book(session), count, [], RULES, reference=VOCABULARY)


def test_names_prompt_may_ask_for_more_than_a_words_prompt_holds(session):
    # Names are short, so one prompt can cover a whole book; lists are long, so fewer per prompt.
    count = RULES.max_lists_per_prompt + 1
    assert count <= RULES.max_names_per_prompt
    assert (
        f"Suggest {count} sub-themes"
        in render_subthemes_prompt(make_book(session), count, [], RULES, reference=VOCABULARY).text
    )


def test_human_only_book_makes_no_names_prompt_and_saves_nothing(session):
    book = make_book(session, human_only=True)
    with pytest.raises(HumanOnlyBook):
        render_subthemes_prompt(book, 3, [], RULES)
    with pytest.raises(HumanOnlyBook):
        save_subthemes(session, book, 4, fixture("valid"), ["Tent Gear"], "Bot", RULES, SCREENS)
    assert session.exec(select(NameEvent)).all() == []


@pytest.mark.parametrize("name", ["valid", "fenced"])
def test_valid_replies_are_accepted(name):
    parsed = parse(name)
    assert not parsed.reply_errors and not parsed.name_errors
    assert parsed.accepted == parsed.suggested


@pytest.mark.parametrize("name", ["truncated", "wrong_shape", "extra_key", "duplicate_key"])
def test_reply_level_errors_reject_the_whole_reply(name):
    parsed = parse(name)
    assert parsed.reply_errors and parsed.accepted == []


def test_more_names_than_asked_is_a_reply_error():
    parsed = parse("valid", count=3)
    assert "expected 1 to 3" in parsed.reply_errors[0] and parsed.accepted == []


def test_each_bad_name_drops_only_itself():
    parsed = parse("hostile", count=8, taken={"fruit"})
    assert parsed.accepted == ["Campfire Foods", "Tent Gear"]
    problems = {name: " ".join(found) for name, found in parsed.name_errors.items()}
    assert "twice" in problems["campfire  FOODS"]
    assert "trademark" in problems["Lego Sets"]  # one harmless word of the name is a mark
    assert "letters A-Z" in problems["<b>Bold</b>"] and "letters A-Z" in problems["Line\nBreak"]
    assert "limit is 40" in problems["An extremely long sub-theme name that cannot be a heading"]
    assert "already used" in problems["Fruit"]


def test_save_stores_reviewed_names_with_the_reply_that_gave_them(session):
    book = make_book(session)
    event = save_subthemes(
        session, book, 4, fixture("valid"), ["Campfire Foods", "My Own Idea"], "TestBot", RULES
    )
    stored = session.exec(select(NameEvent)).one()
    assert (stored.source, stored.model, stored.kind, stored.book_id) == (
        "llm",
        "TestBot",
        "subthemes",
        book.id,
    )
    assert stored.raw_reply == fixture("valid") and "Theme: Camping" in stored.prompt
    assert stored.names == ["Campfire Foods", "My Own Idea"] == event.names
    assert stored.diff["suggested"] == json.loads(fixture("valid"))["subthemes"]
    assert suggested_names(session, book.id) == ["Campfire Foods", "My Own Idea"]


@pytest.mark.parametrize(
    "names",
    [[], ["Tent Gear", "tent  gear"], ["Lego Sets"], ["Fine", "Fine Two", "A", "B", "C"], ["x\ny"]],
)
def test_edited_names_are_judged_by_the_same_rules_and_nothing_is_written(session, names):
    with pytest.raises(ValueError):
        save_subthemes(
            session, make_book(session), 4, fixture("valid"), names, "Bot", RULES, SCREENS
        )
    assert session.exec(select(NameEvent)).all() == []


def test_a_broken_reply_cannot_be_saved_even_with_good_names(session):
    with pytest.raises(ValueError, match="requested shape"):
        save_subthemes(
            session, make_book(session), 4, fixture("wrong_shape"), ["Tent"], "Bot", RULES
        )


def test_a_failed_write_stores_nothing(session, monkeypatch):
    book = make_book(session)
    monkeypatch.setattr(session, "commit", lambda: (_ for _ in ()).throw(RuntimeError("disk")))
    with pytest.raises(RuntimeError):
        save_subthemes(session, book, 4, fixture("valid"), ["Tent Gear"], "Bot", RULES)
    monkeypatch.undo()
    assert session.exec(select(NameEvent)).all() == []


def test_used_names_and_the_next_prompt_avoid_saved_lists_and_stored_names(session):
    book = make_book(session)
    save_subthemes(session, book, 4, fixture("valid"), ["Campfire Foods"], "Bot", RULES)
    save_typed_list(session, book, "Tent Gear", CAMPING.split(), SPEC, RULES, SCREENS)
    assert used_names(session, book.id) == ["Tent Gear", "Campfire Foods"]
    check = check_subthemes(session, book, 4, fixture("valid"), RULES, SCREENS)
    assert "- Campfire Foods" in check.prompt.text and "- Tent Gear" in check.prompt.text
    assert "already used" in " ".join(check.parsed.name_errors["Campfire Foods"])


def test_hand_typed_words_under_a_chatbot_name_still_say_yes_for_text(session):
    book = make_book(session)
    event = save_subthemes(session, book, 4, fixture("valid"), ["Campfire Foods"], "Bot", RULES)
    item = save_typed_list(
        session, book, " campfire  foods ", CAMPING.split(), SPEC, RULES, SCREENS
    )
    assert item.subtheme_event_id == event.id == name_event_for(session, book.id, "CAMPFIRE FOODS")
    text = book_disclosure(session, book.id)["text"]
    assert text.ai_generated
    assert text.evidence == ["sub-theme name: campfire  foods (first draft: llm)"]
    assert name_origins(session, book.id) == {1: ("llm", "Bot")}


def test_a_typed_name_the_chatbot_never_gave_stays_no(session):
    book = make_book(session)
    save_subthemes(session, book, 4, fixture("valid"), ["Campfire Foods"], "Bot", RULES)
    item = save_typed_list(session, book, "Lake Fish", CAMPING.split(), SPEC, RULES, SCREENS)
    assert item.subtheme_event_id is None
    assert not book_disclosure(session, book.id)["text"].ai_generated


def test_a_book_with_no_name_events_is_judged_as_before(session):
    book = make_book(session)
    save_typed_list(session, book, "Lake Fish", CAMPING.split(), SPEC, RULES, SCREENS)
    assert saved_items(session, book.id)[0].subtheme_event_id is None
    assert not book_disclosure(session, book.id)["text"].ai_generated


def test_pasted_words_link_to_the_name_event_too(session):
    book = make_book(session)
    event = save_subthemes(session, book, 4, fixture("valid"), ["Tent Gear"], "Bot", RULES)
    words = json.dumps({"puzzles": [{"subtheme": "Tent Gear", "words": CAMPING.split()}]})
    save_reply(session, book, ["Tent Gear"], words, "Bot", SPEC, RULES, SCREENS)
    assert saved_items(session, book.id)[0].subtheme_event_id == event.id
    assert suggested_names(session, book.id) == []  # the name now has a list
