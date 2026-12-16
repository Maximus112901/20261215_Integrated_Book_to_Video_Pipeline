"""The silhouette prologue of a case reply (root ADR 0010): each defect is refused once."""

import copy
import json

import pytest
from pack_contract.mystery_solver import solve
from pydantic import ValidationError
from rich_fixtures import rich_mystery_reply
from sqlmodel import Session, select
from story_fixtures import make_book, narrative_finale_reply

from puzzlebook.config import load_config
from puzzlebook.content import case_prompt, check_case_reply, save_case_reply, set_story_pack
from puzzlebook.content.cases import MysteryReply, _board_of, facts_of, mystery_value
from puzzlebook.content.llm import case_template_id
from puzzlebook.content.prologue import expected_kind, prologue_problems
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book
from puzzlebook.story import load_pack

CONFIG = load_config()
TOTAL = 20
RULES = load_pack("cruise.v5").pack.prologue
PANELS = [
    "A cook hums over a tray of cups.",
    "A clock on the wall says ten past nine.",
    "A figure steps into the lamplight, a hat on its head.",
    "The lights go out. Something falls.",
    "When the lights return, the cook is still, and the figure is gone.",
]


def make_reply(figure_kind="culprit"):
    """A cruise.v5 reply: the rich reply of the fixtures plus a prologue that passes."""
    reply = rich_mystery_reply()
    culprit = reply["solution"]["culprit"]
    others = [name for name in reply["suspects"] if name != culprit]
    traits = {name: ["tall"] for name in reply["suspects"]}
    traits[culprit] = ["hat", "tall"]
    traits[others[0]] = ["hat"]
    traits[others[1]] = ["slim"]
    traits[others[2]] = ["short"]
    traits[others[3]] = ["broad"]
    reply["prologue"] = {
        "victim": "the cook",
        "time": "Ten past nine",
        "place": reply["places"][0],
        "figure": culprit,
        "traits": traits,
        "detail": "hat",
        "planted": "A clock on the wall says ten past nine.",
        "two_meaning": "Nobody looks at the clock again.",
        "kind": "culprit",
        "panels": PANELS,
    }
    return reply


def stored(reply):
    return mystery_value(MysteryReply(**reply))


def problems(reply, number=1):
    value = stored(reply)
    return prologue_problems(value, number, RULES, _board_of(value))


def broken(path, value):
    reply = make_reply()
    target = reply["prologue"]
    *parents, last = path
    for key in parents:
        target = target[key]
    target[last] = value
    return reply


def test_a_valid_prologue_has_no_problem():
    assert problems(make_reply()) == []


def test_the_fake_out_falls_on_cases_2_5_8_and_never_on_case_1():
    assert [expected_kind(number) for number in range(1, 10)] == [
        "culprit", "fake_out", "culprit", "culprit", "fake_out",
        "culprit", "culprit", "fake_out", "culprit",
    ]  # fmt: skip
    assert any("must have a prologue of kind 'fake_out'" in p for p in problems(make_reply(), 2))
    assert any("kind 'culprit'" in p for p in problems(broken(["kind"], "fake_out"), 1))


@pytest.mark.parametrize(
    ("path", "value", "expected"),
    [
        (["figure"], "Nobody", "one of the suspects"),
        (["place"], "The Moon", "one of the board's places"),
        (["detail"], "cane", "fits 0 suspects|trait of the figure"),
        (["detail"], "umbrella", "not in the pack's list|fits"),
        (["traits", "Rose"], ["hat"], "every suspect"),
    ],
)
def test_a_bad_field_is_refused(path, value, expected):
    import re

    found = problems(broken(path, value))
    assert found and any(re.search(expected, text) for text in found), found


def test_a_detail_that_fits_one_suspect_or_all_is_refused():
    reply = make_reply()
    traits = reply["prologue"]["traits"]
    culprit = reply["prologue"]["figure"]
    for name in traits:
        if name != culprit:
            traits[name] = ["slim"]
    assert any("fits 1 suspects" in p for p in problems(reply))
    for name in traits:
        traits[name] = ["hat"]
    assert any("fits 5 suspects" in p for p in problems(reply))


def test_a_trait_outside_the_closed_list_or_too_many_is_refused():
    reply = make_reply()
    first = reply["suspects"][0]
    reply["prologue"]["traits"][first] = ["wings"]
    assert any("not in the pack's list" in p for p in problems(reply))
    reply = make_reply()
    reply["prologue"]["traits"][first] = ["tall", "short", "broad", "slim"]
    assert any("at most 3" in p for p in problems(reply))


def test_a_culprit_prologue_must_show_the_culprit_and_has_no_explained_by():
    reply = make_reply()
    innocent = next(n for n in reply["suspects"] if n != reply["prologue"]["figure"])
    reply["prologue"]["figure"] = innocent
    reply["prologue"]["traits"][innocent] = ["hat"]
    assert any("figure must be the culprit" in p for p in problems(reply))
    assert any("no explained_by" in p for p in problems(broken(["explained_by"], 1)))


def _clearing_clue(reply):
    """A clue that rules an innocent suspect out on its own, found with the shared solver."""
    value = stored(reply)
    board = _board_of(value)
    culprit = value["solution"]["culprit"]
    for number, clue in enumerate(value["clues"], start=1):
        answers = solve(board, facts_of(clue))
        for name in value["suspects"]:
            if name != culprit and all(answer.suspect != name for answer in answers):
                return number, name
    return None


def test_a_fake_out_is_explained_by_a_clue_that_clears_the_figure_alone():
    reply = make_reply()
    found = _clearing_clue(reply)
    assert found, "the fixture has no clue that clears one suspect alone"
    number, innocent = found
    prologue = reply["prologue"]
    prologue["kind"], prologue["figure"] = "fake_out", innocent
    prologue["traits"][innocent] = ["hat"]
    assert problems(reply, 2) == [p for p in problems(reply, 2) if "explained_by" in p]
    prologue["explained_by"] = number
    assert problems(reply, 2) == []
    wrong = next(n for n in range(1, 11) if n != number and not _clears(reply, n, innocent))
    prologue["explained_by"] = wrong
    assert any("does not rule the figure out on its own" in p for p in problems(reply, 2))
    prologue["figure"] = reply["solution"]["culprit"]
    assert any("figure must be innocent" in p for p in problems(reply, 2))


def _clears(reply, number, name):
    value = stored(reply)
    answers = solve(_board_of(value), facts_of(value["clues"][number - 1]))
    return all(answer.suspect != name for answer in answers)


@pytest.mark.parametrize(
    ("line", "expected"),
    [
        ("The figure is a tall man in a hat.", "gender, an age or a role"),
        ("An old hand turns the clock.", "gender, an age or a role"),
        ("Blood is on the floor.", "describes harm"),
        ("The knife falls from the table.", "describes harm"),
    ],
)
def test_the_text_gives_no_identity_and_no_harm(line, expected):
    reply = make_reply()
    reply["prologue"]["panels"] = [*PANELS[:-1], line]
    assert any(expected in p for p in problems(reply))


def test_the_text_never_names_a_suspect_or_an_answer():
    reply = make_reply()
    reply["prologue"]["panels"] = [*PANELS[:-1], f"{reply['suspects'][0]} turns the clock."]
    assert any("the prologue names" in p for p in problems(reply))


def test_the_form_follows_the_packs_mode_and_the_caps():
    reply = make_reply()
    reply["prologue"].pop("panels")
    reply["prologue"]["text"] = "The lamp flickers."
    assert any("mode is 'panels'" in p for p in problems(reply))
    reply = make_reply()
    reply["prologue"]["text"] = "Both."
    assert any("either text or panels" in p for p in problems(reply))
    assert any("panels: 4 to 6" in p for p in problems(broken(["panels"], PANELS[:2])))
    assert any("over 110" in p for p in problems(broken(["panels"], [*PANELS[:4], "x" * 111])))


def test_a_pack_with_a_prologue_needs_the_rich_board_and_known_traits():
    pack = load_pack("cruise.v5").pack
    data = pack.model_dump()
    data["rich"] = None
    with pytest.raises(ValidationError, match="needs a \\[rich\\]"):
        type(pack).model_validate(data)
    data = pack.model_dump()
    data["prologue"]["traits"] = ["tall", "short", "wings"]
    with pytest.raises(ValidationError, match="prologue traits"):
        type(pack).model_validate(data)
    assert load_pack("cruise.v4").pack.prologue is None


@pytest.fixture
def world(tmp_path):
    engine = open_db(make_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        set_story_pack(session, book, "cruise.v5", TOTAL)
        finale = json.dumps(narrative_finale_reply())
        save_case_reply(
            session, book, 0, finale, "Claude Code (test)", TOTAL,
            CONFIG.kdp.fonts.min_pt, CONFIG.content, None,
        )  # fmt: skip
        yield session, book
    engine.dispose()


def _check(world, reply):
    session, book = world
    return check_case_reply(
        session, book, 1, json.dumps(reply), TOTAL, CONFIG.kdp.fonts.min_pt, CONFIG.content
    )


def test_the_v5_pack_takes_the_v6_prompt_and_a_good_reply_saves(world):
    session, book = world
    assert case_template_id(load_pack("cruise.v5").pack, 1) == "cases-mystery.v6"
    prompt = case_prompt(session, book, 1, TOTAL)
    assert prompt.template_id == "cases-mystery.v6+voice-style.v1"
    # The style rules come before the reply instruction, which stays last (docs/voice-style.md).
    assert prompt.text.index("Writing style") < prompt.text.index("Reply with JSON only")
    assert "no asterisks, braces" in prompt.text
    assert 'kind"' in prompt.text and "closed list: tall, short" in prompt.text
    assert "culprit" in prompt.text and "Ben" not in prompt.text.split("Theme:")[0]
    result = _check(world, make_reply())
    assert result.errors == [] and result.value["prologue"]["kind"] == "culprit"


def test_the_pack_and_the_reply_must_agree_about_the_prologue(world):
    reply = make_reply()
    del reply["prologue"]
    assert any("also needs: prologue" in p for p in _check(world, reply).errors)
    bad = copy.deepcopy(make_reply())
    bad["prologue"]["figure"] = "Nobody"
    assert any("one of the suspects" in p for p in _check(world, bad).errors)


def test_cold_open_sheet_prefills_and_checks_the_printed_prologue():
    from puzzlebook.cold_open import parse_sheet, render_sheet, sheet_problems

    value = {
        "solution": {"place": "Deck", "item": "Rope", "culprit": "Ann"},
        "suspects": ["Ann", "Bob"],
        "prologue": {"victim": "the Captain", "time": "at midnight"},
    }
    text = render_sheet(1, value)
    sheet, _ = parse_sheet(text)
    assert sheet.values["VICTIM"] == "the Captain"
    assert sheet.values["TIME"] == "at midnight"
    wrong = text.replace("VICTIM: the Captain", "VICTIM: the Cook")
    assert any("printed prologue" in p for p in sheet_problems(wrong, value, 1))


def sample_mystery(kind="culprit"):
    from puzzlebook.core.story_shape import StoryMystery, StoryPrologue

    prologue = StoryPrologue(
        victim="the cook",
        time="at ten past nine",
        place="the galley",
        figure="a figure in the doorway",
        detail="hat",
        traits={"A": ["hat"], "B": ["hat", "tall"], "C": ["cane"]},
        planted="a cup",
        two_meaning="a tray",
        kind=kind,
        panels=PANELS[:4],
    )
    return StoryMystery(
        port="Port",
        suspects=["A", "B", "C", "D", "E"],
        places=["P"] * 5,
        items=["I"] * 5,
        hints=["h"] * 3,
        first_puzzle=0,
        puzzle_count=10,
        prologue=prologue,
    )


def test_prologue_pages_draw_and_the_silhouette_is_deterministic():
    from io import BytesIO

    from reportlab.pdfgen.canvas import Canvas

    from puzzlebook.core.layout import page_geometry
    from puzzlebook.core.pdf import register_fonts
    from puzzlebook.core.story_pages import draw_prologue_notice, draw_prologue_scene
    from puzzlebook.core.story_shape import StoryWording

    register_fonts(CONFIG)
    wording = StoryWording()

    def render():
        buffer = BytesIO()
        canvas = Canvas(buffer, invariant=1)
        geometry = page_geometry(CONFIG, 7, 40)
        draw_prologue_scene(canvas, geometry, sample_mystery(), 1, wording)
        canvas.showPage()
        draw_prologue_notice(canvas, geometry, sample_mystery(), 1, wording)
        canvas.showPage()
        canvas.save()
        return buffer.getvalue()

    first = render()
    assert len(first) > 1000
    assert first == render()


def test_a_prologue_adds_two_pages_per_case():
    from test_story_pages import shape

    from puzzlebook.core.story_shape import prologue_numbers, story_page_count

    plain = shape()
    with_prologue = plain.model_copy(
        update={
            "mysteries": [
                plain.mysteries[0].model_copy(update={"prologue": sample_mystery().prologue}),
                plain.mysteries[1],
            ]
        }
    )
    assert len(prologue_numbers(with_prologue)) == 1
    assert story_page_count(with_prologue) == story_page_count(plain) + 2
