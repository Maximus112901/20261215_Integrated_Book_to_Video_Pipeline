"""The story outline in the finale reply (ADR 0031): the pack, the v4 prompts and the checks."""

import json

import pytest
from pydantic import ValidationError
from sqlmodel import Session, select
from story_fixtures import (
    eras_mystery_reply,
    make_book,
    narrative_finale_reply,
    outline_finale_reply,
)
from test_story_pages import CONFIG, RULES

from puzzlebook.cli import main
from puzzlebook.compliance import book_events
from puzzlebook.content import case_prompt, save_case_reply, saved_cases
from puzzlebook.content.llm import PROMPT_DIR, case_template_id
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book
from puzzlebook.story import StoryPack, load_pack

TOTAL = 20
WRITER = "Claude Code (test)"


@pytest.fixture
def world(tmp_path):
    """A two-mystery book on a pack, nothing saved yet."""
    engines = []

    def build(pack: str = "eras.v3") -> Session:
        database = make_book(tmp_path)
        assert main(["--db", str(database), "set-story", "--book", "cruise", "--pack", pack]) == 0
        engines.append(open_db(database))
        return Session(engines[-1])

    yield build
    for engine in engines:
        engine.dispose()


def _book(session: Session) -> Book:
    return session.exec(select(Book).where(Book.slug == "cruise")).one()


def _save(session: Session, part: int, reply: dict):
    return save_case_reply(
        session,
        _book(session),
        part,
        json.dumps(reply),
        WRITER,
        TOTAL,
        CONFIG.kdp.fonts.min_pt,
        RULES,
    )


# --- The pack and the templates ---


def test_the_outline_pack_is_the_one_before_plus_the_outline():
    old, new = load_pack("eras.v2").pack, load_pack("eras.v3").pack
    assert new.outline is not None and old.outline is None
    assert new.model_dump(exclude={"id", "outline"}) == old.model_dump(exclude={"id", "outline"})


@pytest.mark.parametrize("missing", ["character", "narrative"])
def test_an_outline_needs_a_character_and_a_narrative(missing):
    data = load_pack("eras.v3").pack.model_dump()
    data[missing] = None
    if missing == "narrative":
        data["character"] = None
    with pytest.raises(ValidationError, match="outline|character"):
        StoryPack.model_validate(data)


@pytest.mark.parametrize(
    ("pack", "version"),
    [("cruise.v2", "v1"), ("eras.v1", "v2"), ("eras.v2", "v3"), ("eras.v3", "v4")],
)
def test_only_the_outline_pack_takes_the_v4_prompts(pack, version):
    loaded = load_pack(pack).pack
    assert case_template_id(loaded, 0) == f"cases-finale.{version}"
    assert case_template_id(loaded, 1) == f"cases-mystery.{version}"


def test_the_older_templates_ask_for_no_outline():
    for name in ("finale", "mystery"):
        for old in ("v1", "v2", "v3"):
            text = (PROMPT_DIR / f"cases-{name}.{old}.txt").read_text(encoding="utf-8")
            assert "$thread" not in text


# --- The finale reply ---


def test_a_finale_with_an_outline_is_saved_as_model_text(world):
    with world() as session:
        text = case_prompt(session, _book(session), 0, TOTAL).text
        assert "thread" in text and "\n2. Camp 11, Camp 12," in text
        assert _save(session, 0, outline_finale_reply()).errors == []
        saved = saved_cases(session, _book(session).id)[0].value
        assert [entry["setting"] for entry in saved["outline"]] == ["Lisbon", "Rome"]
        assert [event["source"] for event in book_events(session, _book(session).id)][-1] == "llm"


def _broken(change) -> dict:
    reply = outline_finale_reply()
    change(reply)
    return reply


@pytest.mark.parametrize(
    ("reply", "problem"),
    [
        (narrative_finale_reply(), "also needs: thread, payoff, outline"),
        (_broken(lambda reply: reply["outline"].pop()), "expected cases 1 to 2"),
        (_broken(lambda reply: reply["outline"].reverse()), "expected cases 1 to 2"),
        (outline_finale_reply(("Rome", "rome")), "different setting"),
        (outline_finale_reply(("Lisbon", "1920s Hotel")), "outline case 2 setting"),
        (_broken(lambda reply: reply["outline"][0].update(premise="x" * 201)), "premise is 201"),
        (_broken(lambda reply: reply.update(thread="")), "thread is empty"),
    ],
)
def test_a_wrong_outline_is_refused(world, reply, problem):
    with world() as session:
        errors = _save(session, 0, reply).errors
        assert any(problem in error for error in errors), errors
        assert saved_cases(session, _book(session).id) == []


def test_a_pack_without_an_outline_refuses_one(world):
    with world("eras.v2") as session:
        errors = _save(session, 0, outline_finale_reply()).errors
        assert any("no [outline] section" in error for error in errors), errors


# --- The mystery prompt and reply ---


def test_each_mystery_gets_its_part_of_the_outline(world):
    with world() as session:
        _save(session, 0, outline_finale_reply())
        prompt = case_prompt(session, _book(session), 2, TOTAL)
    assert prompt.template_id == "cases-mystery.v4+voice-style.v1"
    assert "logbook" in prompt.text and "It must be exactly the setting" in prompt.text
    assert "- setting: Rome\n" in prompt.text
    assert "1. Another torn page turns up in Lisbon.\n" in prompt.text
    assert "2. Another torn page turns up in Rome. (this mystery)" in prompt.text


def test_a_finale_saved_for_another_pack_gives_no_mystery_prompt(world, monkeypatch):
    with world("eras.v2") as session:
        _save(session, 0, narrative_finale_reply())
        # A pack cannot be changed once cases are saved; this stands in for a damaged record.
        book = _book(session)
        book.story_pack = "eras.v3"
        with pytest.raises(ValueError, match="no story outline"):
            case_prompt(session, book, 1, TOTAL)


def test_a_mystery_must_keep_to_its_planned_setting(world):
    with world() as session:
        _save(session, 0, outline_finale_reply())
        errors = _save(session, 1, eras_mystery_reply("Cairo")).errors
        assert any("not the setting the outline planned" in error for error in errors), errors
        assert _save(session, 1, eras_mystery_reply("LISBON")).errors == []
