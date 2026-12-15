"""The cold open fact sheet of a video case (ADR 0043)."""

from itertools import pairwise

import pytest

from puzzlebook.cold_open import (
    is_fake_out,
    load_sheet,
    parse_sheet,
    render_sheet,
    sheet_path,
    sheet_problems,
    write_sheets,
)

CASE = {
    "suspects": ["Purser", "Captain", "Chef", "Pianist", "Steward"],
    "places": ["Galley", "Library", "Ballroom", "Casino", "Bridge"],
    "items": ["Candlestick", "Rope", "Wrench", "Trophy", "Umbrella"],
    "solution": {"culprit": "Chef", "place": "Galley", "item": "Rope"},
    "clues": [
        {"fact": "at", "names": ["Chef", "Galley"]},
        {"fact": "not_at", "names": ["Captain", "Galley"]},
        {"fact": "at", "names": ["Steward", "Bridge"]},
        {"fact": "not_culprit", "names": ["Purser"]},
    ],
    "opening": "Morning finds the ship's doctor dead and five people with keys and excuses.",
    "reveal": "The clues leave one answer standing.",
}

CULPRIT_SHEET = """\
TYPE: culprit
VICTIM: ship's doctor
LOCATION: Galley
TIME: around 11:40 PM (added)
WEAPON_OR_OBJECT: Rope
CULPRIT: Chef
POV_FIGURE: Chef
FRAME_TARGET: Pianist (added)
MOTIVE_MOMENT: The doctor caught them reading a private letter. (added)
REACTION_SHOCK: They stand frozen in the dark galley. (added)
REACTION_CURSE: The storm keeps every passenger on board tonight. (added)
REACTION_PLAN: Point everyone at the Pianist, seen leaving the galley earlier. (added)
SUSPECT_SILHOUETTES:
- Purser: tall, slim build, short hair, peaked cap, long coat, no prop
- Captain: tall, broad build, short hair, peaked cap, long coat, no prop
- Chef: average height, broad build, short hair, tall chef's hat, apron over trousers, no prop
- Pianist: average height, slim build, long hair, no hat, tailcoat, no prop
- Steward: average height, broad build, curly hair, no hat, short jacket, no prop
SHARED_TRAITS: average height, broad build, short hair, no prop
PLANTED_CLUE: none
"""

FAKE_OUT_SHEET = (
    CULPRIT_SHEET.replace("TYPE: culprit", "TYPE: fake_out")
    .replace("POV_FIGURE: Chef", "POV_FIGURE: Purser")
    .replace(
        "REACTION_PLAN: Point everyone at the Pianist, seen leaving the galley earlier.",
        "REACTION_PLAN: Hide the torn letter and stay out of it.",
    )
    .replace(
        "SHARED_TRAITS: average height, broad build, short hair, no prop",
        "SHARED_TRAITS: tall, peaked cap, long coat",
    )
)


def test_a_sheet_that_agrees_with_the_case_passes():
    assert sheet_problems(CULPRIT_SHEET, CASE, 1) == []
    assert sheet_problems(FAKE_OUT_SHEET, CASE, 2) == []


@pytest.mark.parametrize(
    ("old", "new", "expected"),
    [
        ("TIME: around 11:40 PM (added)\n", "", "missing: TIME"),
        ("TIME:", "WHEN:", "unknown field WHEN"),
        ("TIME: around 11:40 PM (added)", "TIME:", "empty: TIME"),
        ("CULPRIT: Chef\n", "CULPRIT: Chef\nCULPRIT: Chef\n", "CULPRIT is given twice"),
        ("PLANTED_CLUE: none\n", "PLANTED_CLUE: none\nThe camera pans left.\n", "not `FIELD"),
        ("PLANTED_CLUE: none\n", "PLANTED_CLUE: none\n" + "\n" * 20, "keep it under 40"),
        ("SUSPECT_SILHOUETTES:", "SUSPECT_SILHOUETTES: five", "on the lines below it"),
        ("TYPE: culprit", "TYPE: fake_out", "TYPE must be culprit for case 1"),
        ("CULPRIT: Chef", "CULPRIT: Purser", "the solution's culprit, Chef"),
        ("LOCATION: Galley", "LOCATION: Library", "the solution's place, Galley"),
        ("WEAPON_OR_OBJECT: Rope", "WEAPON_OR_OBJECT: Wrench", "the solution's item, Rope"),
        ("POV_FIGURE: Chef", "POV_FIGURE: Purser", "POV_FIGURE is the culprit"),
        ("FRAME_TARGET: Pianist", "FRAME_TARGET: Chef", "innocent suspect other than"),
        ("FRAME_TARGET: Pianist", "FRAME_TARGET: Captain", "the Captain was not in the Galley"),
        ("FRAME_TARGET: Pianist", "FRAME_TARGET: Steward", "puts the Steward in the Bridge"),
        ("FRAME_TARGET: Pianist", "FRAME_TARGET: Bosun", "'Bosun' is not a suspect"),
        ("- Steward: average", "- Stewart: average", "must name each suspect once"),
        ("long hair, no hat, tailcoat, no prop", "long hair, tailcoat, no prop", "give 6 traits"),
        ("short hair, no prop\n", "short hair, no prop, long coat\n", "'long coat' is not"),
        ("average height, broad build, short hair, no prop", "short hair, no prop", "at least 3"),
        ("They stand frozen", "The Purser stands frozen", "REACTION_SHOCK names Purser"),
        ("in the dark galley", "in an apron over trousers", "only POV_FIGURE has"),
        ("caught them", "caught him", "gendered pronoun: him"),
        ("on board tonight", "on board; music swells", "production word: music"),
        ("VICTIM: ship's doctor", "VICTIM: ship's cook", "VICTIM is not in the case"),
    ],
)
def test_each_wrong_sheet_is_refused(old, new, expected):
    assert old in CULPRIT_SHEET
    problems = sheet_problems(CULPRIT_SHEET.replace(old, new, 1), CASE, 1)
    assert any(expected in problem for problem in problems), problems


def test_the_fields_must_keep_their_order():
    lines = CULPRIT_SHEET.splitlines()
    lines[2], lines[3] = lines[3], lines[2]
    _, problems = parse_sheet("\n".join(lines))
    assert any("out of order" in problem for problem in problems)


def test_an_added_victim_and_a_warning_are_accepted():
    added = CULPRIT_SHEET.replace("VICTIM: ship's doctor", "VICTIM: ship's cook (added)")
    assert sheet_problems(added, CASE, 1) == []
    two = CULPRIT_SHEET.replace("average height, broad build, short hair, no prop", "no prop, tall")
    assert any("not a POV_FIGURE trait" in problem for problem in sheet_problems(two, CASE, 1))
    short = CULPRIT_SHEET.replace(
        "average height, broad build, short hair, no prop", "short hair, no prop"
    )
    warning = "WARNING: the cast has few shared outlines\n"
    warned = short.replace("PLANTED_CLUE", warning + "PLANTED_CLUE")
    assert sheet_problems(warned, CASE, 1) == []


def test_a_fake_out_follows_an_innocent_suspect_and_never_hides_the_weapon():
    culprit_pov = FAKE_OUT_SHEET.replace("FIGURE: Purser", "FIGURE: Chef")
    problems = sheet_problems(culprit_pov, CASE, 2)
    assert any("fake_out case POV_FIGURE is an innocent" in problem for problem in problems)
    hidden = FAKE_OUT_SHEET.replace("the torn letter", "the Rope")
    assert any("must not hide the weapon" in problem for problem in sheet_problems(hidden, CASE, 2))
    problems = sheet_problems(CULPRIT_SHEET, CASE, 2)
    assert any("TYPE must be fake_out" in problem for problem in problems)


@pytest.mark.parametrize("cases", range(1, 11))
def test_fake_outs_are_spread_and_never_first(cases):
    picked = [number for number in range(1, cases + 1) if is_fake_out(number)]
    assert 1 not in picked
    assert all(later - earlier > 1 for earlier, later in pairwise(picked))
    assert len(picked) == (cases + 1) // 3


def test_a_new_sheet_holds_the_case_facts_and_is_never_overwritten(tmp_path):
    [path] = write_sheets(tmp_path, "book", [(1, CASE)])
    assert path == sheet_path(tmp_path, "book", 1)
    text = path.read_text(encoding="utf-8")
    assert "LOCATION: Galley\n" in text and "POV_FIGURE: Chef\n" in text and "- Pianist:\n" in text
    assert "POV_FIGURE:\n" in render_sheet(2, CASE)  # a fake-out leaves the figure to choose
    problems = sheet_problems(text, CASE, 1)
    assert any("empty: VICTIM, TIME" in problem for problem in problems)
    path.write_text(CULPRIT_SHEET, encoding="utf-8", newline="\n")
    assert write_sheets(tmp_path, "book", [(1, CASE)]) == []
    assert load_sheet(path, CASE, 1) == path.read_bytes()


def test_load_sheet_refuses_a_missing_or_mis_encoded_file(tmp_path):
    path = sheet_path(tmp_path, "book", 1)
    with pytest.raises(ValueError, match="run cold-open first"):
        load_sheet(path, CASE, 1)
    path.parent.mkdir(parents=True)
    path.write_bytes(b"\xef\xbb\xbf" + CULPRIT_SHEET.encode("utf-8"))
    with pytest.raises(ValueError, match="byte order mark"):
        load_sheet(path, CASE, 1)
    path.write_bytes(CULPRIT_SHEET.replace("Rope", "R\x01ope").encode("utf-8"))
    with pytest.raises(ValueError, match="control character"):
        load_sheet(path, CASE, 1)
