"""Case picture phrases through the reply door (ADR 0024, Slice B)."""

import json
from pathlib import Path

import pytest
from sqlmodel import Session, select
from story_fixtures import make_book, write_reply
from test_narrative_pages import _save_narrative_book
from test_story_pages import RULES

from puzzlebook.cli import main
from puzzlebook.compliance import book_disclosure, book_events, item_origins
from puzzlebook.content import (
    BriefMissing,
    HumanOnlyBook,
    illustration_prompt,
    save_illustration_reply,
    saved_cases,
    saved_illustrations,
    saved_items,
)
from puzzlebook.content.wordlists import WordEntry
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent

TOTAL = 20
WRITER = "Claude Code (test)"


def reply(*entries: tuple[int, str]) -> str:
    return json.dumps({"illustrations": [{"case": case, "object": text} for case, text in entries]})


GOOD = reply((1, "a brass lantern"), (2, "an old sea chart"))


@pytest.fixture
def session(tmp_path):
    engine = open_db(_save_narrative_book(tmp_path))
    with Session(engine) as session:
        yield session
    engine.dispose()


def _book(session: Session) -> Book:
    return session.exec(select(Book).where(Book.slug == "cruise")).one()


def _save(session: Session, raw: str, screens=None):
    return save_illustration_reply(session, _book(session), raw, WRITER, TOTAL, RULES, screens)


def test_the_prompt_holds_the_openings_and_neither_a_solution_nor_an_owner_detail(session):
    book = _book(session)
    prompt = illustration_prompt(session, book, TOTAL)
    mysteries = saved_cases(session, book.id)[1:]
    assert prompt.template_id == "illustrations.v1"
    for item in mysteries:
        line = f"Case {item.position} ({item.value['port']}): {item.value['opening']}"
        assert line in prompt.text
        # The openings name no part of the answer, so neither may anything built around them.
        assert item.value["hints"][2] not in prompt.text
    assert book.author not in prompt.text and book.title not in prompt.text


def test_a_good_reply_saves_each_phrase_with_an_llm_event(session):
    lists_before = len(saved_items(session, _book(session).id))
    check = _save(session, f"```json\n{GOOD}\n```")
    book = _book(session)

    assert check.errors == [] and check.phrases == {1: "a brass lantern", 2: "an old sea chart"}
    items = saved_illustrations(session, book.id)
    assert [(item.position, item.category, item.value) for item in items] == [
        (1, "text", {"object": "a brass lantern"}),
        (2, "text", {"object": "an old sea chart"}),
    ]
    events = [e for e in book_events(session, book.id) if e["item_kind"] == "illustration"]
    assert [(e["source"], e["model"], e["template_id"]) for e in events] == [
        ("llm", WRITER, "illustrations.v1")
    ] * 2
    assert all(e["prompt"] and e["raw_reply"] and e["prompt_hash"] for e in events)
    evidence = book_disclosure(session, book.id)["text"].evidence
    assert "Case picture 1 (first draft: llm)" in evidence
    # A phrase is never read as a word list or a case, though it shares their position numbers.
    assert len(saved_items(session, book.id)) == lists_before
    assert len(saved_cases(session, book.id)) == 3
    assert item_origins(session, book.id)[1] != ("llm", WRITER)


def _solution(session: Session, case: int) -> dict:
    return saved_cases(session, _book(session).id)[case].value["solution"]


@pytest.mark.parametrize(
    ("raw", "message"),
    [
        ("no json here", "no JSON object"),
        ('{"illustrations": []}', "case 1 has no entry"),
        (reply((1, "a lantern")), "case 2 has no entry"),
        (reply((1, "a lantern"), (2, "a map"), (3, "a bell")), "case 3 is not a mystery"),
        (reply((1, "a lantern"), (1, "a bell"), (2, "a map")), "case 1 has more than one entry"),
        (reply((1, "a lantern"), (2, "   ")), "case 2: object is empty"),
        (reply((1, "a lantern"), (2, "a " + "very " * 12 + "long map")), "the limit is 60"),
        (reply((1, "a lantern"), (2, "a map\nand a bell")), "one line of plain text"),
        (reply((1, "a lantern"), (2, "a ro\u200bpe")), "hidden or control character"),
        (reply((1, "a lantern"), (2, "a map\u009b31m")), "hidden or control character"),
        (GOOD.replace('"case": 1', '"case": "1"'), "not in the requested shape"),
        (GOOD.replace('"case": 1', '"case": 1, "note": "x"'), "not in the requested shape"),
        (GOOD.replace('"case": 1', '"case": 1, "case": 1'), "duplicate key"),
        (GOOD[:-1] + ', "extra": 1}', "not in the requested shape"),
    ],
)
def test_a_bad_reply_is_refused_and_nothing_is_saved(session, raw, message):
    check = _save(session, raw)
    assert check.phrases is None
    assert any(message in error for error in check.errors), check.errors
    assert saved_illustrations(session, _book(session).id) == []


@pytest.mark.parametrize("part", ["culprit", "place", "item"])
def test_a_phrase_naming_any_part_of_its_own_solution_is_refused(session, part):
    name = _solution(session, 1)[part]
    check = _save(session, reply((1, f"the old {name.upper()} box"), (2, "a map")))
    assert check.errors == [f"case 1: object names {name}, which is part of the solution"]
    assert saved_illustrations(session, _book(session).id) == []


def test_a_screened_word_is_refused(session):
    def screen(entry: WordEntry) -> str | None:
        return "is screened" if entry.grid == "LANTERN" else None

    check = _save(session, GOOD, [screen])
    assert check.errors == ["case 1: object 'lantern' is screened"]


def test_saved_phrases_cannot_be_replaced(session):
    _save(session, GOOD)
    with pytest.raises(ValueError, match="already saved"):
        illustration_prompt(session, _book(session), TOTAL)
    with pytest.raises(ValueError, match="already saved"):
        _save(session, reply((1, "a bell"), (2, "a map")))
    assert len(saved_illustrations(session, _book(session).id)) == 2


def test_a_long_writer_name_is_refused_before_anything_is_saved(session):
    with pytest.raises(ValueError, match="chatbot name"):
        save_illustration_reply(session, _book(session), GOOD, "x" * 41, TOTAL, RULES)
    assert saved_illustrations(session, _book(session).id) == []


def test_a_human_only_book_gets_no_prompt_and_takes_no_reply(session):
    book = _book(session)
    book.human_only = True
    session.add(book)
    session.commit()
    events = len(session.exec(select(ProvenanceEvent)).all())
    with pytest.raises(HumanOnlyBook):
        illustration_prompt(session, _book(session), TOTAL)
    with pytest.raises(HumanOnlyBook):
        _save(session, GOOD)
    assert len(session.exec(select(ProvenanceEvent)).all()) == events


def test_a_book_without_a_brief_gets_no_prompt(tmp_path):
    new = ["new-book", "--slug", "bare", "--title", "T", "--author", "A", "--theme", "Cruise"]
    assert _commands(tmp_path)(*new, "--seed", "1", "--puzzles", "20") == 0
    engine = open_db(tmp_path / "t.db")
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "bare")).one()
        with pytest.raises(BriefMissing):
            illustration_prompt(session, book, TOTAL)
    engine.dispose()


def _commands(tmp_path: Path):
    def run(*arguments: str) -> int:
        return main(["--db", str(tmp_path / "t.db"), *arguments])

    return run


def test_a_pack_without_openings_and_a_missing_mystery_are_refused(tmp_path, capsys):
    make_book(tmp_path)
    run = _commands(tmp_path)
    prompt = ["illustration-prompt", "--book", "cruise"]
    assert run(*prompt) == 1 and "no story pack" in capsys.readouterr().err
    run("set-story", "--book", "cruise", "--pack", "cruise.v1")
    assert run(*prompt) == 1 and "no [narrative] section" in capsys.readouterr().err
    run("set-story", "--book", "cruise", "--pack", "cruise.v3")
    assert run(*prompt) == 1 and "missing: [1, 2]" in capsys.readouterr().err


def test_the_commands_check_save_and_show_in_status(tmp_path, capsys):
    _save_narrative_book(tmp_path)
    run = _commands(tmp_path)
    status = ["status", "--book", "cruise", "--out", str(tmp_path / "out")]
    file = str(write_reply(tmp_path, "pictures.json", GOOD))

    assert run(*status) == 0
    assert "Case pictures: 0 of 2 phrases saved, 0 drawn" in capsys.readouterr().out
    assert run("illustration-prompt", "--book", "cruise") == 0
    assert "illustrations.v1" in capsys.readouterr().err
    assert run("check-illustrations", "--book", "cruise", "--file", file) == 0
    assert "Checked: the reply passes" in capsys.readouterr().out
    save = ["save-illustrations", "--book", "cruise", "--chatbot", WRITER, "--file", file]
    assert run(*save) == 0
    assert "Saved: case 1: a brass lantern" in capsys.readouterr().out
    assert run(*status) == 0
    assert "Case pictures: 2 of 2 phrases saved, 0 drawn" in capsys.readouterr().out
    assert run(*save) == 1
    assert "already saved" in capsys.readouterr().err

    bad = str(write_reply(tmp_path, "bad.json", reply((1, "a lantern"))))
    assert run("check-illustrations", "--book", "cruise", "--file", bad) == 1
