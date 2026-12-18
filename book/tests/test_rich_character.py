"""A rich pack with a series character, and moving a saved book to it (ADR 0029, amendment 2)."""

from datetime import date

import pytest
from sqlmodel import Session, select
from story_fixtures import eras_mystery_reply, make_book, narrative_finale_reply, write_reply

from puzzlebook.cli import main
from puzzlebook.content import set_story_pack, story_setup
from puzzlebook.content.llm import PROMPT_DIR, case_template_id
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, PublishEvent
from puzzlebook.story import LoadedPack, load_pack

TOTAL = 20


@pytest.mark.parametrize(
    ("pack_id", "plain", "with_character"),
    [("cruise.v4", "v5", "v7"), ("cruise.v5", "v6", "v8")],
)
def test_a_rich_pack_with_a_character_takes_the_prompt_that_describes_her(
    pack_id, plain, with_character
):
    pack = load_pack(pack_id).pack
    named = pack.model_copy(update={"character": "auburn-curls"})
    assert case_template_id(pack, 1) == f"cases-mystery.{plain}"
    assert case_template_id(named, 1) == f"cases-mystery.{with_character}"
    before = (PROMPT_DIR / f"cases-mystery.{plain}.txt").read_text(encoding="utf-8")
    after = (PROMPT_DIR / f"cases-mystery.{with_character}.txt").read_text(encoding="utf-8")
    sentence = " The detective is an adult woman who looks like this: $character"
    assert after == before.replace("$detective." + " The book", f"$detective.{sentence} The book")
    assert sentence in after


def test_a_rich_pack_may_name_a_character_but_still_has_no_outline():
    pack = load_pack("cruise.v4").pack
    record = pack.model_dump() | {"character": "auburn-curls"}
    assert type(pack).model_validate(record).character == "auburn-curls"
    record |= {"outline": {}}
    with pytest.raises(ValueError, match="cannot yet have an outline"):
        type(pack).model_validate(record)


def test_wintermere_v2_is_v1_plus_the_character():
    old, new = load_pack("wintermere.v1").pack, load_pack("wintermere.v2").pack
    assert (old.character, new.character) == (None, "auburn-curls-1893")
    assert new.model_dump(exclude={"id", "character"}) == old.model_dump(
        exclude={"id", "character"}
    )


@pytest.fixture
def session(tmp_path):
    """A book on eras.v1 with its finale saved; eras.v2 is that pack plus the character."""
    database = make_book(tmp_path)
    assert main(["--db", str(database), "set-story", "--book", "cruise", "--pack", "eras.v1"]) == 0
    for part, reply in (("finale", narrative_finale_reply()), ("1", eras_mystery_reply())):
        path = write_reply(tmp_path, f"reply{part}.json", reply)
        save = ["save-cases", "--book", "cruise", "--chatbot", "test", "--part", part]
        assert main(["--db", str(database), *save, "--file", str(path)]) == 0
    engine = open_db(database)
    with Session(engine) as session:
        yield session
    engine.dispose()


def _book(session: Session) -> Book:
    return session.exec(select(Book).where(Book.slug == "cruise")).one()


def test_a_saved_book_may_move_to_the_same_pack_with_a_character(session):
    set_story_pack(session, _book(session), "eras.v2", TOTAL)
    assert _book(session).story_pack == "eras.v2"
    # Not back again: the move only ever adds a character.
    with pytest.raises(ValueError, match="would not fit"):
        set_story_pack(session, _book(session), "eras.v1", TOTAL)


def test_a_submitted_book_is_never_moved(session):
    session.add(
        PublishEvent(book_id=_book(session).id, format="paperback", published_on=date(2026, 12, 1))
    )
    session.commit()
    with pytest.raises(ValueError, match="would not fit"):
        set_story_pack(session, _book(session), "eras.v2", TOTAL)


def test_a_pack_that_changes_anything_else_is_refused(session, monkeypatch):
    def changed(pack_id):
        loaded = load_pack(pack_id)
        if pack_id != "eras.v2":
            return loaded
        return LoadedPack(loaded.pack.model_copy(update={"setting": "elsewhere"}), loaded.sha256)

    monkeypatch.setattr(story_setup, "load_pack", changed)
    with pytest.raises(ValueError, match="would not fit"):
        set_story_pack(session, _book(session), "eras.v2", TOTAL)
    assert _book(session).story_pack == "eras.v1"
