"""The factory's cold open fact sheet is untrusted input: parsed strictly, never repaired."""

from pathlib import Path

import pytest

from kdp_longform.application.cold_open_facts import parse_cold_open_facts, sheet_name
from kdp_longform.domain.errors import PackError
from kdp_longform.domain.story import Mystery, Solution

# A synthetic sheet in the factory's format (its ADR 0043). The names are invented: no book data.
SAMPLE = (Path(__file__).parent / "fixtures" / "cold_open" / "case-003-cold-open.md").read_text(
    encoding="utf-8"
)
SUSPECTS = ("Miller", "Carter", "Weaver", "Travelling Fiddler", "Retired Clerk")
MYSTERY = Mystery(
    number=3,
    subtheme="mill",
    port="Fenwick",
    suspects=SUSPECTS,
    places=("Grain Loft", "Water Wheel", "Counting House"),
    items=("Iron Hook", "Millstone Pick", "Rope"),
    solution=Solution("Retired Clerk", "Grain Loft", "Iron Hook"),
    clues=(),
    missing_words=(),
    hints=(),
)


def parse(text: str, mystery: Mystery = MYSTERY):
    return parse_cold_open_facts(text, mystery, "case-003-cold-open.md")


def test_the_factory_sample_parses_with_its_added_marks():
    facts = parse(SAMPLE)
    assert facts.kind == "culprit"
    assert facts.pov_figure == facts.culprit == "Retired Clerk"
    assert facts.frame_target == "Carter"  # "(added)" is stripped from a name too
    assert facts.time.text == "around 3:40 AM" and facts.time.added
    assert facts.victim.text == "visiting buyer" and not facts.victim.added
    assert facts.silhouette("Retired Clerk")[2] == "hair in a high bun"
    assert facts.shared_parts() == {"height", "build", "hat", "clothing shape", "carried prop"}
    assert facts.planted_clue.startswith("a candle stub")
    assert facts.warning == ""


def test_windows_line_ends_and_blank_lines_are_allowed():
    text = SAMPLE.replace("\n", "\r\n").replace("VICTIM:", "\r\nVICTIM:")
    assert parse(text).victim.text == "visiting buyer"


def test_an_optional_warning_is_kept():
    text = SAMPLE.replace("PLANTED_CLUE:", "WARNING: the carter is an added fact\nPLANTED_CLUE:")
    assert parse(text).warning == "the carter is an added fact"


def test_sheet_name_matches_the_factory_export():
    assert sheet_name(3) == "case-003-cold-open.md"


def swapped(old: str, new: str):
    assert old in SAMPLE, old
    return SAMPLE.replace(old, new, 1)


def without_line(start: str):
    return "\n".join(line for line in SAMPLE.splitlines() if not line.startswith(start))


@pytest.mark.parametrize(
    ("text", "message"),
    [
        (swapped("TIME:", "HOUR:"), "unknown field HOUR"),
        (swapped("VICTIM: visiting buyer", "VICTIM: visiting buyer\nTIME: noon"), "out of order"),
        (SAMPLE + "PLANTED_CLUE: none\n", "PLANTED_CLUE is repeated"),
        (swapped("TIME: around 3:40 AM (added)", "TIME: "), "TIME is empty"),
        (without_line("MOTIVE_MOMENT"), "out of order"),
        (without_line("PLANTED_CLUE"), "missing fields: PLANTED_CLUE"),
        (SAMPLE + "\n" * 20, "lines: a sheet has fewer than 40"),
        (swapped("TYPE: culprit", "TYPE: twist"), "not culprit or fake_out"),
        (swapped(", no prop\n- Carter", "\n- Carter"), "six parts"),
        (swapped("- Weaver", "- Miller"), "twice: Miller"),
        (swapped("- Weaver", "- Silk Weaver"), "not a suspect: Silk Weaver"),
        (without_line("- Weaver"), "missing: Weaver"),
        (swapped("SHARED_TRAITS: average height", "SHARED_TRAITS: tall"), "not on the POV_FIGURE"),
        (swapped("FRAME_TARGET: Carter", "FRAME_TARGET: Bell Boy"), "not a suspect"),
        (swapped("CULPRIT: Retired Clerk", "CULPRIT: Miller"), "the solution says"),
        (swapped("LOCATION: Grain Loft", "LOCATION: Counting House"), "the solution says"),
        (swapped("WEAPON_OR_OBJECT: Iron Hook", "WEAPON_OR_OBJECT: Rope"), "the solution"),
        (swapped("FRAME_TARGET: Carter", "FRAME_TARGET: Retired Clerk"), "the culprit or"),
        (swapped("TYPE: culprit", "TYPE: fake_out"), "not the culprit"),
        (swapped("POV_FIGURE: Retired Clerk", "POV_FIGURE: Miller"), "follows the culprit"),
        (swapped("staring at the still", "staring at her still"), "gendered pronoun: her"),
        (swapped("Point everyone", "He points everyone"), "gendered pronoun: he"),
        (swapped("TYPE: culprit", "TYPE culprit"), "not `FIELD: value`"),
        ("- Miller: a, b, c, d, e, f\n" + SAMPLE, "belongs under SUSPECT_SILHOUETTES"),
        (swapped("SUSPECT_SILHOUETTES:", "SUSPECT_SILHOUETTES: five"), "on the lines below"),
    ],
)
def test_a_bad_sheet_is_refused(text, message):
    with pytest.raises(PackError, match=message):
        parse(text)


def test_a_fake_out_follows_an_innocent_suspect():
    text = swapped("TYPE: culprit", "TYPE: fake_out")
    text = text.replace("POV_FIGURE: Retired Clerk", "POV_FIGURE: Miller")
    text = text.replace(
        "SHARED_TRAITS: average height, medium build", "SHARED_TRAITS: medium build"
    )
    facts = parse(text)
    assert facts.kind == "fake_out" and facts.pov_figure == "Miller"
    assert facts.shared_parts() >= {"build"}
