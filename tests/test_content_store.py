from pathlib import Path

import pytest
from briefs import VOCABULARY, add_brief, add_brief_to_file
from sqlalchemy import text
from sqlalchemy.exc import DatabaseError
from sqlmodel import Session, select

from puzzlebook.cli import main
from puzzlebook.compliance import book_disclosure
from puzzlebook.config import load_config
from puzzlebook.content import (
    HumanOnlyBook,
    book_prompt,
    book_spec,
    edit_list,
    load_trademark_screen,
    save_reply,
    save_typed_list,
    saved_items,
)
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.puzzles.base import ContentSpec

FIXTURES = Path(__file__).parent / "fixtures" / "replies"
ROOT = Path(__file__).resolve().parent.parent
SPEC = ContentSpec(kind="words", per_puzzle=15, min_len=4, max_len=12)
RULES = load_config().content
SCREENS = [load_trademark_screen(ROOT / RULES.trademark_file)]
SUBTHEMES = ["Fruit", "Vegetables"]
FRUIT = "APPLE PEAR PLUM CHERRY GRAPE LEMON MANGO PEACH MELON BERRY LIME GUAVA PAPAYA APRICOT KIWI"


@pytest.fixture
def session(tmp_path):
    with Session(open_db(tmp_path / "test.db")) as session:
        yield session


def make_book(session, slug="garden", human_only=False, brief=True) -> Book:
    book = Book(slug=slug, title="T", author="A", theme="Garden", seed=1, page_count=24)
    book.human_only = human_only
    session.add(book)
    session.commit()
    if brief:
        add_brief(session, book)
    return book


def paste(session, book, name, subthemes=SUBTHEMES, chatbot="TestBot"):
    raw = (FIXTURES / f"{name}.txt").read_text(encoding="utf-8")
    return save_reply(session, book, subthemes, raw, chatbot, SPEC, RULES, SCREENS)


def events(session):
    return list(session.exec(select(ProvenanceEvent).order_by(ProvenanceEvent.id)))


def test_pasted_reply_saves_lists_with_full_provenance(session):
    book = make_book(session)
    result = paste(session, book, "valid")
    assert result.saved == SUBTHEMES and not result.errors and result.follow_up is None
    items = saved_items(session, book.id)
    assert [(item.position, item.subtheme) for item in items] == [(1, "Fruit"), (2, "Vegetables")]
    first = events(session)[0]
    prompt = book_prompt(book, SUBTHEMES, SPEC, RULES, reference=VOCABULARY)
    assert "trowel" in first.prompt  # the research is part of the evidence
    assert (first.source, first.model) == ("llm", "TestBot")
    assert (first.template_id, first.prompt_hash) == (prompt.template_id, prompt.prompt_hash)
    assert first.template_hash == prompt.template_hash and first.prompt == prompt.text
    assert first.raw_reply == (FIXTURES / "valid.txt").read_text(encoding="utf-8")


def test_good_lists_are_saved_and_the_failed_one_gets_a_follow_up_prompt(session):
    book = make_book(session)
    result = paste(session, book, "trademark")
    assert result.saved == ["Fruit"]
    assert any("trademark" in problem for problem in result.errors)
    assert "1. Vegetables" in result.follow_up.text and "Fruit" not in result.follow_up.text
    assert [item.subtheme for item in saved_items(session, book.id)] == ["Fruit"]


def test_reply_level_error_saves_nothing(session):
    book = make_book(session)
    result = paste(session, book, "wrong_order")
    assert result.saved == [] and saved_items(session, book.id) == []
    assert "1. Fruit" in result.follow_up.text and "2. Vegetables" in result.follow_up.text
    assert events(session) == []


def test_a_failure_while_saving_leaves_nothing(session, monkeypatch):
    book = make_book(session)
    real_commit = session.commit
    monkeypatch.setattr(session, "commit", lambda: (_ for _ in ()).throw(RuntimeError("disk")))
    with pytest.raises(RuntimeError):
        paste(session, book, "valid")
    monkeypatch.setattr(session, "commit", real_commit)
    assert saved_items(session, book.id) == [] and events(session) == []


def test_a_saved_subtheme_is_not_saved_twice(session):
    book = make_book(session)
    paste(session, book, "valid")
    result = paste(session, book, "valid")
    assert result.saved == [] and sum("already saved" in e for e in result.errors) == 2
    assert len(saved_items(session, book.id)) == 2


def test_repeat_cap_counts_words_across_separate_pastes(session):
    book = make_book(session)
    paste(session, book, "valid", ["Fruit", "Vegetables"])
    for index in range(RULES.max_word_repeats - 1):
        save_typed_list(session, book, f"More fruit {index}", FRUIT.split(), SPEC, RULES, SCREENS)
    with pytest.raises(ValueError, match="limit of"):
        save_typed_list(session, book, "Too much fruit", FRUIT.split(), SPEC, RULES, SCREENS)


def test_human_only_book_makes_no_prompt_and_takes_no_reply(session):
    book = make_book(session, human_only=True)
    with pytest.raises(HumanOnlyBook):
        book_prompt(book, SUBTHEMES, SPEC, RULES)
    with pytest.raises(HumanOnlyBook):
        paste(session, book, "valid")
    assert saved_items(session, book.id) == [] and events(session) == []


@pytest.mark.parametrize("name", ["", "  ", "Bot\nName", "x" * 41])
def test_chatbot_name_must_be_one_short_line(session, name):
    with pytest.raises(ValueError, match="chatbot name"):
        paste(session, make_book(session), "valid", chatbot=name)


def test_typed_list_and_edit_are_human_events_and_the_edit_records_a_diff(session):
    book = make_book(session, human_only=True)
    item = save_typed_list(session, book, "Fruit", FRUIT.split(), SPEC, RULES, SCREENS)
    edited = FRUIT.replace("KIWI", "FIGS").split()
    edit_list(session, book, item.position, edited, SPEC, RULES, SCREENS)
    first, second = events(session)
    assert (first.source, first.prompt, first.raw_reply) == ("human", None, None)
    assert second.source == "human" and second.diff == {"removed": ["KIWI"], "added": ["FIGS"]}
    assert "FIGS" in saved_items(session, book.id)[0].value


@pytest.mark.parametrize("words", [FRUIT.split()[:5], FRUIT.replace("KIWI", "LEGO").split()])
def test_typed_list_is_validated_like_a_pasted_one(session, words):
    with pytest.raises(ValueError):
        save_typed_list(session, make_book(session), "Fruit", words, SPEC, RULES, SCREENS)


def test_edit_refuses_an_unknown_position_and_a_no_op(session):
    book = make_book(session)
    item = save_typed_list(session, book, "Fruit", FRUIT.split(), SPEC, RULES, SCREENS)
    with pytest.raises(ValueError, match="No list at position"):
        edit_list(session, book, 9, FRUIT.split(), SPEC, RULES, SCREENS)
    with pytest.raises(ValueError, match="unchanged"):
        edit_list(session, book, item.position, FRUIT.split(), SPEC, RULES, SCREENS)


@pytest.mark.parametrize(
    "statement", ["UPDATE provenanceevent SET source='human'", "DELETE FROM provenanceevent"]
)
def test_database_refuses_to_change_the_provenance_log(session, statement):
    paste(session, make_book(session), "valid")
    with pytest.raises(DatabaseError, match="append-only"):
        session.execute(text(statement))
    session.rollback()
    assert events(session)[0].source == "llm"


def test_a_database_with_another_schema_version_is_refused(tmp_path):
    path = tmp_path / "old.db"
    open_db(path).dispose()
    import sqlite3

    with sqlite3.connect(path) as connection:
        connection.execute("PRAGMA user_version = 99")
    with pytest.raises(ValueError, match="schema version 99"):
        open_db(path)


def test_a_human_edit_after_an_llm_draft_stays_yes(session):
    book = make_book(session)
    paste(session, book, "valid")
    assert book_disclosure(session, book.id)["text"].ai_generated
    edited = FRUIT.split()
    edit_list(session, book, 1, edited, SPEC, RULES, SCREENS)
    assert book_disclosure(session, book.id)["text"].ai_generated


def test_cli_paste_to_disclosure_and_human_only_refusal(tmp_path, capsys):
    db = ["--db", str(tmp_path / "cli.db")]

    def new_book(slug, *extra):
        args = ["new-book", "--slug", slug, "--title", "T", "--author", "A", "--theme", "Garden"]
        return main([*db, *args, "--seed", "1", *extra])

    assert new_book("garden") == 0
    add_brief_to_file(tmp_path / "cli.db", "garden")
    arguments = ["--book", "garden", "--subtheme", "Fruit", "--subtheme", "Vegetables"]
    reply = str(FIXTURES / "trademark.txt")
    code = main([*db, "save-reply", *arguments, "--chatbot", "Bot", "--file", reply])
    output = capsys.readouterr().out
    assert code == 1 and "Saved: Fruit" in output and "Paste this to ask again" in output
    assert main([*db, "disclosure", "--book", "garden"]) == 0
    assert "text: YES, AI-generated" in capsys.readouterr().out

    assert new_book("mine", "--human-only") == 0
    assert main([*db, "prompt", "--book", "mine", "--subtheme", "Fruit"]) == 1
    assert "human-only" in capsys.readouterr().err


def test_book_spec_keeps_position_order_and_book_settings(session):
    book = make_book(session)
    paste(session, book, "valid")
    spec = book_spec(session, book, SPEC, RULES, SCREENS)
    assert [puzzle.subtheme for puzzle in spec.puzzles] == SUBTHEMES
    assert (spec.seed, spec.page_count, spec.params["size"]) == (1, 24, book.grid_size)


def test_book_spec_needs_saved_lists(session):
    with pytest.raises(ValueError, match="no saved word lists"):
        book_spec(session, make_book(session), SPEC, RULES, SCREENS)


def test_book_spec_rechecks_screens_changed_since_the_save(session, tmp_path):
    book = make_book(session)
    save_typed_list(session, book, "Fruit", FRUIT.split(), SPEC, RULES, SCREENS)
    blocked = tmp_path / "blocked.txt"
    blocked.write_text("CHERRY\n", encoding="utf-8")
    with pytest.raises(ValueError, match="CHERRY.*trademark"):
        book_spec(session, book, SPEC, RULES, [load_trademark_screen(blocked)])
