"""The case content kind (ADR 0019): prompts, strict checks, saving through the one door."""

import json

import pytest
from sqlmodel import Session, select
from story_fixtures import PHRASE, finale_reply, make_book, mystery_reply

from puzzlebook.compliance.disclosure import book_disclosure
from puzzlebook.compliance.provenance import first_drafts, item_origins, name_origins
from puzzlebook.config import load_config
from puzzlebook.content import (
    BriefMissing,
    HumanOnlyBook,
    book_spec,
    case_prompt,
    check_case_reply,
    save_case_reply,
    saved_cases,
    saved_items,
    set_story_pack,
)
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.puzzles import casefile
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.puzzles.wordsearch import PlacementError

CONFIG = load_config()
RULES = CONFIG.content
TOTAL = 20
FINALE, MYSTERY = 0, 1


@pytest.fixture
def world(tmp_path):
    engine = open_db(make_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        set_story_pack(session, book, "cruise.v1", TOTAL)
        yield session, book
    engine.dispose()


def world_ids(world):
    session, book = world
    return session, book.id


def raw(data) -> str:
    return data if isinstance(data, str) else json.dumps(data)


def check(world, part, data):
    session, book = world
    return check_case_reply(
        session, book, part, raw(data), TOTAL, CONFIG.kdp.fonts.min_pt, RULES, None
    )


def save(world, part, data, writer="Claude Code (test)"):
    session, book = world
    return save_case_reply(
        session, book, part, raw(data), writer, TOTAL, CONFIG.kdp.fonts.min_pt, RULES, None
    )


def save_finale(world, phrase=PHRASE):
    assert save(world, FINALE, finale_reply(phrase)).saved == "Finale"


def test_finale_prompt_holds_the_inputs_and_no_owner_detail(world):
    session, book = world
    prompt = case_prompt(session, book, FINALE, TOTAL)
    assert prompt.template_id == "cases-finale.v1+voice-style.v1"
    assert "Cruise" in prompt.text and "exactly 20 letters" in prompt.text
    assert "trowel, compost" in prompt.text  # the brief's vocabulary
    assert book.author not in prompt.text
    assert prompt == case_prompt(session, book, FINALE, TOTAL)  # deterministic


def test_mystery_prompt_needs_the_finale_and_then_carries_its_phrase(world):
    session, book = world
    with pytest.raises(ValueError, match="Save the finale first"):
        case_prompt(session, book, MYSTERY, TOTAL)
    save_finale(world)
    prompt = case_prompt(session, book, MYSTERY, TOTAL)
    assert prompt.template_id == "cases-mystery.v1+voice-style.v1"
    assert PHRASE in prompt.text and "1. Camp 1:" in prompt.text
    assert '"fact": "at", "names": ["<suspect>", "<place>"]' in prompt.text
    assert "The <suspect> was in the <place>." in prompt.text


def test_gates_refuse_before_anything_is_made(world):
    session, book = world
    with pytest.raises(ValueError, match="The part is 0"):
        case_prompt(session, book, 3, TOTAL)
    with pytest.raises(ValueError, match="Save all 30 word lists"):
        case_prompt(session, book, FINALE, 30)  # a whole number of mysteries, but 20 are saved
    book.story_pack = None
    with pytest.raises(ValueError, match="no story pack"):
        case_prompt(session, book, FINALE, TOTAL)
    book.story_pack = "cruise.v1"
    book.human_only = True
    with pytest.raises(HumanOnlyBook):
        case_prompt(session, book, FINALE, TOTAL)


def test_no_prompt_without_a_research_brief(world):
    session, _ = world
    # The brief log is append-only, so a book without one is a second book.
    bare = Book(slug="bare", title="T", author="A", theme="Cruise", seed=1, page_count=18)
    bare.story_pack = "cruise.v1"
    session.add(bare)
    session.commit()
    with pytest.raises(BriefMissing):
        case_prompt(session, bare, FINALE, TOTAL)


def test_set_story_refuses_what_it_cannot_serve(world):
    session, book = world
    with pytest.raises(ValueError, match="do not divide into mysteries of 10"):
        set_story_pack(session, book, "cruise.v1", 12)
    book.human_only = True
    with pytest.raises(ValueError, match="human-only"):
        set_story_pack(session, book, "cruise.v1", TOTAL)


def test_a_saved_case_is_llm_content_with_its_prompt_and_reply(world):
    session, book = world
    reply = raw(finale_reply())
    result = save_case_reply(
        session, book, FINALE, reply, "Claude Code (test)", TOTAL, 7.0, RULES, None
    )
    assert result.saved == "Finale" and result.errors == []
    item = saved_cases(session, book.id)[0]
    assert item.kind == "case" and item.position == 0 and item.subtheme_key == "case:finale"
    assert item.value == {
        "phrase": PHRASE,
        "confession": "I did it, and I would do it again.",
    }
    event = session.exec(
        select(ProvenanceEvent).where(ProvenanceEvent.content_item_id == item.id)
    ).one()
    assert (event.source, event.model) == ("llm", "Claude Code (test)")
    assert event.raw_reply == reply and event.template_id == "cases-finale.v1+voice-style.v1"
    drafts = {draft.label: draft.source for draft in first_drafts(session, book.id)}
    assert drafts["Finale"] == "llm"
    assert book_disclosure(session, book.id)["text"].ai_generated


def test_a_valid_mystery_saves_and_the_part_cannot_be_saved_twice(world):
    save_finale(world)
    assert check(world, MYSTERY, mystery_reply()).errors == []
    assert save(world, MYSTERY, mystery_reply()).saved == "Mystery 1"
    stored = saved_cases(*world_ids(world))[1].value
    assert stored["port"] == "Lisbon" and len(stored["clues"]) == 10
    assert stored["missing_words"][0] == "PURSER"  # print form, as word lists are stored
    again = save(world, MYSTERY, mystery_reply(port="Rome"))
    assert again.saved is None and "already saved" in again.errors[0]


def save_revision(world, part, data, writer="Claude Code (test)"):
    session, book = world
    return save_case_reply(
        session, book, part, raw(data), writer, TOTAL, CONFIG.kdp.fonts.min_pt, RULES, None, True
    )


def test_a_revision_replaces_the_case_and_the_log_keeps_both_events(world):
    """ADR 0037: the newest item of a part counts; the first draft stays in provenance."""
    session, book = world
    save_finale(world)
    original = saved_cases(session, book.id)[0]
    revised_reply = finale_reply(PHRASE)
    revised_reply["confession"] = "Detective Auburn Curls was right."
    assert save_revision(world, FINALE, revised_reply).saved == "Finale"
    current = saved_cases(session, book.id)
    assert len(current) == 1 and current[0].id != original.id
    assert current[0].value["confession"] == "Detective Auburn Curls was right."
    assert current[0].subtheme_key == "case:finale:r2"
    events = session.exec(
        select(ProvenanceEvent).where(
            ProvenanceEvent.content_item_id.in_([original.id, current[0].id])
        )
    ).all()
    assert sorted(event.source for event in events) == ["llm", "llm"]
    assert {event.model for event in events} == {"Claude Code (test)"}
    third = save_revision(world, FINALE, revised_reply)
    assert third.saved == "Finale"
    assert saved_cases(session, book.id)[0].subtheme_key == "case:finale:r3"


def test_a_revision_still_has_to_pass_every_check_and_needs_a_saved_part(world):
    session, book = world
    nothing = save_revision(world, FINALE, finale_reply(PHRASE))
    assert nothing.saved is None and "nothing to revise" in nothing.errors[0]
    save_finale(world)
    wrong_phrase = save_revision(world, FINALE, finale_reply("TOOSHORT"))
    assert wrong_phrase.saved is None and wrong_phrase.errors
    assert len(saved_cases(session, book.id)) == 1
    assert saved_cases(session, book.id)[0].subtheme_key == "case:finale"


def test_case_items_stay_out_of_every_list_reader(world):
    session, book = world
    before = (len(saved_items(session, book.id)), item_origins(session, book.id))
    save_finale(world)
    save(world, MYSTERY, mystery_reply())
    assert len(saved_items(session, book.id)) == before[0] == TOTAL
    assert item_origins(session, book.id).keys() == before[1].keys()
    assert name_origins(session, book.id) == {}
    spec = REGISTRY["wordsearch"].content_spec
    # The fixture's 20 lists share words more often than the repeat cap allows; the cap is not
    # what this test is about.
    loose = RULES.model_copy(update={"max_word_repeats": 5})
    # A story book with a mystery still unsaved is refused, not built as a plain word search.
    with pytest.raises(ValueError, match="Cases still to save"):
        book_spec(session, book, spec, loose, [])
    save(world, MYSTERY + 1, mystery_reply(port="Rome", seed=5))
    book_data = book_spec(session, book, spec, loose, [])
    assert [puzzle.subtheme for puzzle in book_data.puzzles][:2] == ["Camp 1", "Camp 2"]


def mutate(change):
    def apply(reply):
        change(reply)
        return reply

    return apply


def swap_name(old, new):
    return lambda reply: json.loads(json.dumps(reply).replace(f'"{old}"', f'"{new}"'))


@pytest.mark.parametrize(
    ("change", "problem"),
    [
        (mutate(lambda reply: reply.update(extra=1)), "not in the requested shape"),
        (mutate(lambda reply: reply["suspects"].pop()), "suspects: expected 5, got 4"),
        (mutate(lambda reply: reply["clues"][0].update(fact="stole")), "unknown fact kind"),
        (
            mutate(lambda reply: reply["clues"][0].update(fact="at", names=["Nobody", "Galley"])),
            "not on the board in that slot",
        ),
        (
            mutate(
                lambda reply: reply.update(clues=[{"fact": "not_scene", "names": ["Galley"]}] * 10)
            ),
            "possible answers",
        ),
        (mutate(lambda reply: reply["clues"].pop()), "expected 10 clues, got 9"),
        (mutate(lambda reply: reply["missing_words"].__setitem__(0, "Lighthouse")), "not a name"),
        (mutate(lambda reply: reply["missing_words"].__setitem__(1, "Purser")), "used twice"),
        (mutate(lambda reply: reply["hints"].pop()), "expected 3 hints"),
        (
            mutate(lambda reply: reply["hints"].__setitem__(2, "It was them.")),
            "hint 3 is the answer",
        ),
        (mutate(lambda reply: reply.update(port="Bad<Port")), "use letters A-Z"),
        (swap_name("Chef", "Purser"), "appears more than once on the board"),
        (swap_name("Purser", "Pack"), "appears inside the grid word"),
    ],
)
def test_a_bad_mystery_is_refused_with_the_reason_and_nothing_is_saved(world, change, problem):
    save_finale(world)
    result = save(world, MYSTERY, change(mystery_reply()))
    assert result.saved is None
    assert any(problem in found for found in result.errors), result.errors
    assert len(saved_cases(*world_ids(world))) == 1  # only the finale


@pytest.mark.parametrize(
    "reply_text", ["no json here", '{"port": "x"', '{"port": "a", "port": "b"}']
)
def test_a_reply_that_is_not_strict_json_is_refused(world, reply_text):
    save_finale(world)
    assert check(world, MYSTERY, reply_text).errors


def test_a_clue_that_cannot_be_built_is_refused_before_saving(world, monkeypatch):
    save_finale(world)

    def too_long(*_arguments, **_keywords):
        raise PlacementError("the 40-letter clue needed free cells")

    monkeypatch.setattr(casefile.CASE_FILE, "generate", too_long)
    errors = check(world, MYSTERY, mystery_reply()).errors
    assert errors and all("cannot be built" in error for error in errors)


def test_a_clue_that_cannot_fill_the_final_puzzle_is_refused(world):
    save_finale(world, phrase="Z" * 20)  # no clue sentence holds a Z
    errors = check(world, MYSTERY, mystery_reply()).errors
    assert any("no clue holds the letters Z" in error for error in errors)


def test_a_second_mystery_uses_its_own_lists_and_cannot_reuse_a_port(world):
    save_finale(world)
    assert save(world, MYSTERY, mystery_reply()).saved == "Mystery 1"
    reused = check(world, 2, mystery_reply(port="Lisbon", seed=5)).errors
    assert any("already used by another mystery" in problem for problem in reused)
    assert save(world, 2, mystery_reply(port="Rome", seed=5)).saved == "Mystery 2"
    assert [item.position for item in saved_cases(*world_ids(world))] == [0, 1, 2]


@pytest.mark.parametrize(
    ("phrase", "problem"),
    [
        ("TOO SHORT", "needs exactly 20"),
        ("THE CAPTAIN DID IT", "needs exactly 20"),
        ("", "is empty"),
    ],
)
def test_a_finale_phrase_must_have_one_letter_per_puzzle(world, phrase, problem):
    result = save(world, FINALE, finale_reply(phrase))
    assert result.saved is None and any(problem in found for found in result.errors)
