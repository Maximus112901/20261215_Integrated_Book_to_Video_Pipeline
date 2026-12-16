"""The richer mystery (ADR 0009): a pack with [rich] takes the v5 reply and its checks."""

import copy
import json

import pytest
from pack_contract.mystery_solver import Answer, Board
from rich_fixtures import BOARD, METHODS, MOTIVES, SEED, WINDOWS, make_clues, rich_mystery_reply
from sqlmodel import Session, select
from story_fixtures import make_book, narrative_finale_reply

from puzzlebook.config import load_config
from puzzlebook.content import (
    case_prompt,
    check_case_reply,
    save_case_reply,
    saved_cases,
    set_story_pack,
)
from puzzlebook.content.cases import (
    _deduction_problems,
    rendered_clues,
)
from puzzlebook.content.real_names import parse_real_names
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.story import load_pack
from puzzlebook.video_pack import format_version_of
from puzzlebook.video_pack_checks import _mystery_problems

CONFIG = load_config()
TOTAL = 20
FINALE, MYSTERY = 0, 1


@pytest.fixture
def world(tmp_path):
    engine = open_db(make_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        set_story_pack(session, book, "cruise.v4", TOTAL)
        assert save(session, book, FINALE, narrative_finale_reply()).saved == "Finale"
        yield session, book
    engine.dispose()


def check(world, reply, real_names=None):
    session, book = world
    return check_case_reply(
        session,
        book,
        MYSTERY,
        json.dumps(reply),
        TOTAL,
        CONFIG.kdp.fonts.min_pt,
        CONFIG.content,
        None,
        False,
        real_names,
    )


def save(session, book, part, reply):
    return save_case_reply(
        session,
        book,
        part,
        json.dumps(reply),
        "Claude Code (test)",
        TOTAL,
        CONFIG.kdp.fonts.min_pt,
        CONFIG.content,
        None,
    )


def test_the_fixture_seed_still_packs():
    assert make_clues(SEED) is not None


def test_a_rich_pack_reads_and_a_base_pack_does_not_have_the_section():
    assert load_pack("cruise.v4").pack.rich.max_clue_letters == 48
    assert load_pack("cruise.v3").pack.rich is None


def test_the_mystery_prompt_is_v5_and_names_the_new_parts(world):
    session, book = world
    prompt = case_prompt(session, book, MYSTERY, TOTAL)
    assert prompt.template_id == "cases-mystery.v5+voice-style.v1"
    for expected in ("motives", "at most 48 letters", "herrings", "steps", "The Purser"[:0]):
        assert expected in prompt.text
    assert "not_crime_window" in prompt.text and book.author not in prompt.text


def test_the_finale_prompt_stays_v2(world):
    session, book = world
    assert case_prompt(session, book, FINALE, TOTAL).template_id == "cases-finale.v2+voice-style.v1"


def test_a_rich_mystery_saves_as_llm_with_both_facts(world):
    session, book = world
    assert check(world, rich_mystery_reply()).errors == []
    assert save(session, book, MYSTERY, rich_mystery_reply()).saved == "Mystery 1"
    stored = saved_cases(session, book.id)[1]
    assert any("also" in clue for clue in stored.value["clues"])
    assert stored.value["herrings"] == [1] and len(stored.value["steps"]) == 2
    event = session.exec(
        select(ProvenanceEvent).where(ProvenanceEvent.content_item_id == stored.id)
    ).one()
    assert (event.source, event.template_id) == ("llm", "cases-mystery.v5+voice-style.v1")
    assert format_version_of({"cases": [{"value": stored.value}]}) == 7
    pack = load_pack("cruise.v4").pack
    assert all(len(sentence) > 0 for sentence in rendered_clues(pack, stored.value))


def test_a_saved_rich_mystery_passes_the_export_checks(world):
    session, book = world
    save(session, book, MYSTERY, rich_mystery_reply())
    value = saved_cases(session, book.id)[1].value
    pack = load_pack("cruise.v4").pack
    puzzles = [
        {"position": i, "missing_word": word, "clue": sentence}
        for i, (word, sentence) in enumerate(
            zip(value["missing_words"], rendered_clues(pack, value), strict=True), start=1
        )
    ]
    problems = _mystery_problems(1, value, puzzles, True)
    assert not [problem for problem in problems if "clue" in problem and "fact" in problem]
    assert not any("second fact" in problem or "board" in problem for problem in problems)


def test_an_older_reply_is_refused_for_a_rich_pack(world):
    reply = rich_mystery_reply()
    for key in ("motives", "windows", "methods", "herrings", "steps"):
        del reply[key]
    errors = check(world, reply).errors
    assert any("[rich] section, so the reply also needs" in error for error in errors)


def test_rich_parts_are_refused_for_a_pack_without_the_section(tmp_path):
    engine = open_db(make_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        set_story_pack(session, book, "cruise.v3", TOTAL)
        save(session, book, FINALE, narrative_finale_reply())
        errors = check((session, book), rich_mystery_reply()).errors
    engine.dispose()
    assert any("has no [rich] section; remove" in error for error in errors)
    assert any("remove from solution" in error for error in errors)
    assert any("remove 'also' from clue" in error for error in errors)


def broken(change):
    reply = copy.deepcopy(rich_mystery_reply())
    change(reply)
    return reply


def drop_second_fact(reply):
    for clue in reply["clues"]:
        clue.pop("also", None)


def herring_on_culprit(reply):
    culprit = reply["solution"]["culprit"]
    reply["clues"][0] = {"fact": "at", "names": [culprit, reply["solution"]["place"]]}


def wrong_step(reply):
    reply["steps"][0] = {"deduction": ["is", "item", reply["solution"]["item"]], "clues": [2]}


def last_step_not_culprit(reply):
    reply["steps"][-1]["deduction"] = ["not", "suspect", "Chef"]


def one_step(reply):
    del reply["steps"][0]


def bad_slot(reply):
    reply["steps"][0]["deduction"] = ["is", "colour", "Red"]


def herring_not_a_clue(reply):
    reply["herrings"] = [11]


def long_clue(reply):
    reply["clues"][5]["also"] = {"fact": "motive", "names": ["Captain", "Spite"]}
    reply["clues"][5]["fact"], reply["clues"][5]["names"] = "motive", ["Purser", "Greed"]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        (drop_second_fact, "possible answers"),
        (herring_on_culprit, "herring"),
        (wrong_step, "does not follow"),
        (last_step_not_culprit, "last step"),
        (one_step, "at least 2 steps"),
        (bad_slot, "not a board slot"),
        (herring_not_a_clue, "not clue numbers"),
    ],
)
def test_each_defect_is_refused(world, change, expected):
    errors = check(world, broken(change)).errors
    assert any(expected in error for error in errors), errors


def test_a_clue_over_the_letter_cap_is_refused(world):
    session, book = world
    reply = rich_mystery_reply()
    reply["clues"][5] = {
        "fact": "motive",
        "names": ["Purser", "Greed"],
        "also": {"fact": "method", "names": ["Candlestick", "Poison"]},
    }
    errors = check(world, reply).errors
    assert any("letters; at most 48 fit" in error for error in errors), errors


def test_a_clue_that_names_the_culprit_alone_is_refused():
    board = Board(["Ann"], ["Hall"], ["Cup"], ["Debt"], ["Dawn"], ["Poison"])
    facts = [[("at", "Ann", "Hall")]]
    answer = Answer("Ann", "Hall", "Cup", "Debt", "Dawn", "Poison")
    rich = load_pack("cruise.v4").pack.rich
    value = {"herrings": [], "steps": []}
    problems = _deduction_problems(value, board, facts, answer, rich)
    assert any("names the culprit alone" in problem for problem in problems)


def test_a_herring_that_leaves_the_culprit_unproved_is_refused(world):
    reply = rich_mystery_reply()
    # Clue 2 is a needed clue, not a herring; removing its first fact breaks the proof.
    reply["herrings"] = [1, 2, 3, 4, 5, 6]
    errors = check(world, reply).errors
    assert any("herring" in error for error in errors), errors


def test_the_real_names_list_refuses_a_matching_story(world):
    reply = rich_mystery_reply()
    reply["opening"] = "The ship docks at dawn near the Marie Celeste and a quiet unease spreads."
    names = parse_real_names("# ships\nMarie Celeste | place | CONFIRMED | https://example.org\n")
    errors = check(world, reply, names).errors
    assert any("real-names list: 'Marie Celeste'" in error for error in errors)


def test_a_combination_matches_only_when_every_part_is_there(world):
    reply = rich_mystery_reply()
    names = parse_real_names(
        f"Purser+{METHODS[0]} | combination | UNSURE | https://example.org\n"
        f"Purser+Zeppelin | combination | UNSURE | https://example.org\n"
    )
    errors = check(world, reply, names).errors
    flagged = [error for error in errors if "real-names list" in error]
    assert flagged == ["the story holds this combination from the real-names list: 'Purser+Poison'"]


def test_a_bad_real_names_line_is_refused():
    with pytest.raises(ValueError, match="line 2"):
        parse_real_names("# ok\nJust a name\n")
    with pytest.raises(ValueError, match="at least two parts"):
        parse_real_names("Purser | combination | CONFIRMED | x\n")


def test_the_board_and_the_fixtures_agree():
    assert len(MOTIVES) == len(WINDOWS) == len(METHODS) == 5
    assert BOARD.motives == MOTIVES


def test_check_cases_reads_the_book_list_and_notes_when_it_is_missing(
    tmp_path, monkeypatch, capsys
):
    from story_fixtures import write_reply
    from test_video_pack import _project

    from puzzlebook.cli import main

    root = _project(tmp_path, monkeypatch)
    db = ["--db", str(make_book(tmp_path))]
    assert main([*db, "set-story", "--book", "cruise", "--pack", "cruise.v4"]) == 0
    finale = write_reply(tmp_path, "finale.json", narrative_finale_reply())
    save = ["save-cases", "--book", "cruise", "--chatbot", "Claude Code (test)"]
    assert main([*db, *save, "--part", "finale", "--file", str(finale)]) == 0
    reply = rich_mystery_reply()
    reply["opening"] = "The ship docks at dawn near the Marie Celeste and a quiet unease spreads."
    path = write_reply(tmp_path, "1.json", reply)
    check = [*db, "check-cases", "--book", "cruise", "--part", "1", "--file", str(path)]
    capsys.readouterr()

    assert main(check) == 0  # no list: a note, and nothing is checked against names
    assert "no real-names list" in capsys.readouterr().err

    names = root.parent / "assets" / "books" / "cruise" / "real-names.txt"
    names.parent.mkdir(parents=True)
    names.write_text("Marie Celeste | place | CONFIRMED | https://example.org\n", encoding="utf-8")
    assert main(check) == 1
    assert "real-names list: 'Marie Celeste'" in capsys.readouterr().out
    save_one = [*db, *save, "--part", "1", "--file", str(path)]
    assert main(save_one) == 1  # the save door uses the same check
    assert "Nothing saved" in capsys.readouterr().out
