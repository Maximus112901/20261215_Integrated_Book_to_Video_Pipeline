"""The narrative case fields (ADR 0021, step 9c): a pack with [narrative] takes the v2 reply."""

import json

import pytest
from sqlmodel import Session, select
from story_fixtures import (
    PHRASE,
    finale_reply,
    make_book,
    mystery_reply,
    narrative_finale_reply,
    narrative_mystery_reply,
)

from puzzlebook.config import load_config
from puzzlebook.content import (
    case_prompt,
    check_case_reply,
    save_case_reply,
    saved_cases,
    saved_items,
    set_story_pack,
)
from puzzlebook.content.story_book import story_content
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.story import StoryPack, load_pack

CONFIG = load_config()
TOTAL = 20
FINALE, MYSTERY = 0, 1


def open_world(tmp_path, pack_id):
    engine = open_db(make_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        set_story_pack(session, book, pack_id, TOTAL)
        yield session, book
    engine.dispose()


@pytest.fixture
def v3(tmp_path):
    yield from open_world(tmp_path, "cruise.v3")


@pytest.fixture
def v1(tmp_path):
    yield from open_world(tmp_path, "cruise.v1")


@pytest.fixture(params=["v1", "v3"])
def world(request):
    return request.getfixturevalue(request.param)


def check(world, part, data):
    session, book = world
    raw = data if isinstance(data, str) else json.dumps(data)
    return check_case_reply(
        session, book, part, raw, TOTAL, CONFIG.kdp.fonts.min_pt, CONFIG.content, None
    )


def save(world, part, data):
    session, book = world
    return save_case_reply(
        session,
        book,
        part,
        json.dumps(data),
        "Claude Code (test)",
        TOTAL,
        CONFIG.kdp.fonts.min_pt,
        CONFIG.content,
        None,
    )


def save_finale(world):
    assert save(world, FINALE, narrative_finale_reply()).saved == "Finale"


def test_the_pack_picks_the_prompt_version(world):
    session, book = world
    narrative = book.story_pack == "cruise.v3"
    prompt = case_prompt(session, book, FINALE, TOTAL)
    assert prompt.template_id == (
        "cases-finale.v2+voice-style.v1" if narrative else "cases-finale.v1+voice-style.v1"
    )
    assert ("prologue" in prompt.text) is narrative
    assert book.author not in prompt.text


def test_the_mystery_prompt_carries_the_arc_and_the_closed_tag_list(v3):
    session, book = v3
    save_finale(v3)
    prompt = case_prompt(session, book, MYSTERY, TOTAL)
    assert prompt.template_id == "cases-mystery.v2+voice-style.v1"
    for expected in ("Inspector Rose", "has a feeling about the trip", "at most 140 characters"):
        assert expected in prompt.text
    assert "kitchen, books, dance" in prompt.text and "rope, blade, bottle" in prompt.text


def test_a_narrative_case_saves_as_llm_with_its_fields(v3):
    session, book = v3
    save_finale(v3)
    assert save(v3, MYSTERY, narrative_mystery_reply()).saved == "Mystery 1"
    finale, mystery = saved_cases(session, book.id)
    assert finale.value["detective"] == "Inspector Rose"
    assert len(mystery.value["beats"]) == 10 and mystery.value["item_tags"][1] == "rope"
    event = session.exec(
        select(ProvenanceEvent).where(ProvenanceEvent.content_item_id == mystery.id)
    ).one()
    assert (event.source, event.template_id) == ("llm", "cases-mystery.v2+voice-style.v1")


def test_a_v1_reply_is_refused_for_a_narrative_pack(v3):
    assert "needs: detective, prologue, epilogue" in check(v3, FINALE, finale_reply()).errors[0]
    save_finale(v3)
    errors = check(v3, MYSTERY, mystery_reply()).errors
    assert any("also needs: opening, beats, reveal" in error for error in errors)


def test_narrative_fields_are_refused_for_a_pack_without_the_section(v1):
    refused = check(v1, FINALE, narrative_finale_reply()).errors
    assert "has no [narrative] section; remove: detective" in refused[0]


def swap_in(key, value):
    return lambda reply: reply | {key: value}


def name_in_opening(reply):
    return reply | {"opening": f"The {reply['solution']['culprit']} is up to something."}


def rewrite_beat(index, text):
    def apply(reply):
        beats = list(reply["beats"])
        beats[index] = text
        return reply | {"beats": beats}

    return apply


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (rewrite_beat(0, "x" * 141), "beat 1 is 141 characters; the limit is 140"),
        (swap_in("beats", ["A beat."] * 9), "expected 10 beats, one per puzzle, got 9"),
        (rewrite_beat(2, "The Pianist was seen near the Galley."), "beat 3 names"),
        (name_in_opening, "opening names"),
        (swap_in("opening", "A tightrope act on deck."), None),  # "Rope" is not in "tightrope"
        (swap_in("item_tags", ["plain", "rope", "tool", "trophy", "gun"]), "'gun' is not in"),
        (swap_in("place_tags", ["kitchen"]), "place_tags: expected 5, one per name, got 1"),
        (swap_in("reveal", "line one\nline two"), "reveal must be one line"),
        (swap_in("reveal", ""), "reveal is empty"),
    ],
)
def test_a_bad_narrative_is_refused_with_the_reason(v3, change, problem):
    save_finale(v3)
    reply = change(narrative_mystery_reply())
    result = save(v3, MYSTERY, reply)
    if problem is None:
        assert result.saved == "Mystery 1"
        return
    assert result.saved is None
    assert any(problem in found for found in result.errors), result.errors
    assert len(saved_cases(*(v3[0], v3[1].id))) == 1  # only the finale


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (swap_in("detective", "Rose <script>"), "detective use letters A-Z"),
        (swap_in("prologue", "p" * 601), "prologue is 601 characters; the limit is 600"),
        (swap_in("epilogue", "one\ntwo"), "epilogue must be one line"),
    ],
)
def test_a_bad_narrative_finale_is_refused(v3, change, problem):
    result = save(v3, FINALE, change(narrative_finale_reply()))
    assert result.saved is None and any(problem in found for found in result.errors)


def test_the_story_shape_carries_the_narrative_to_core(v3):
    session, book = v3
    save_finale(v3)
    assert save(v3, MYSTERY, narrative_mystery_reply()).saved == "Mystery 1"
    assert save(v3, 2, narrative_mystery_reply("Rome", seed=5)).saved == "Mystery 2"
    _, shape = story_content(book, saved_items(session, book.id), saved_cases(session, book.id))
    assert shape.detective == "Inspector Rose" and shape.prologue.startswith("The liner")
    assert shape.mysteries[0].beats[0].startswith("Something is noticed")
    assert shape.phrase == PHRASE


def test_a_pack_must_list_plain_and_no_duplicate_tags():
    base = load_pack("cruise.v3").pack.model_dump(mode="json")
    for bad in (["rope"], ["plain", "plain"], ["plain", "Rope"]):
        broken = base | {"narrative": {"place_tags": bad, "item_tags": ["plain"]}}
        with pytest.raises(ValueError):
            StoryPack.model_validate(broken)
