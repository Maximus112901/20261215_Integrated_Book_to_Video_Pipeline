"""The story package: packs, the clue solver and the final-puzzle boxes (ADR 0019)."""

from random import Random

import pytest

from puzzlebook.story import (
    Answer,
    Mystery,
    assign_boxes,
    fact_problem,
    load_pack,
    render_clue,
    solve,
    stuck_letters,
)
from puzzlebook.story.pack import PACK_DIR

MYSTERY = Mystery(
    ["Purser", "Captain", "Chef", "Pianist", "Steward"],
    ["Galley", "Library", "Ballroom", "Casino", "Bridge"],
    ["Rope", "Wrench", "Trophy", "Umbrella", "Candlestick"],
)


def test_cruise_pack_loads_with_a_hash_and_renders_each_fact():
    loaded = load_pack("cruise.v1")
    assert loaded.pack.authored_by == "llm" and loaded.pack.board_size == 5
    assert len(loaded.sha256) == 64
    assert render_clue(loaded.pack, ("at", "Chef", "Galley")) == "The Chef was in the Galley."
    assert render_clue(loaded.pack, ("not_culprit", "Chef")) == "The Chef is innocent."


def test_cruise_v2_adds_a_setting_and_keeps_the_v1_wording():
    v1, v2 = load_pack("cruise.v1"), load_pack("cruise.v2")
    assert v1.pack.setting is None
    assert v2.pack.setting == "a cruise ship and its ports of call"
    assert v2.pack.clues == v1.pack.clues and v2.pack.labels == v1.pack.labels
    assert v1.sha256 != v2.sha256


def test_cruise_v3_has_page_wording_and_earlier_packs_have_none():
    assert load_pack("cruise.v1").pack.pages is None and load_pack("cruise.v2").pack.pages is None
    pages = load_pack("cruise.v3").pack.pages
    assert pages.howto_heading == "Welcome Aboard"
    assert pages.board_heading == "Case {number}: {port}"  # left out, so the built-in text


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        ('hint_labels = ["Nudge", "Hint"]', "hint_labels"),
        ('board_heading = "Case {nummber}"', "only these braces"),
        ('confession_heading = ""', "non-empty"),
        ('finale_heading = "The {port} Puzzle"', "none"),
        ('typo_heading = "x"', "typo_heading"),
    ],
)
def test_pack_pages_that_cannot_print_are_refused(tmp_path, line, reason):
    text = (PACK_DIR / "cruise.v3.toml").read_text(encoding="utf-8")
    (tmp_path / "cruise.v3.toml").write_text(f"{text}{line}\n", encoding="utf-8")
    with pytest.raises(ValueError, match=reason):
        load_pack("cruise.v3", tmp_path)


@pytest.mark.parametrize("pack_id", ["../config", "cruise", "Cruise.v1", "nope.v1", "a/b.v1"])
def test_pack_id_is_checked_before_it_touches_a_path(pack_id):
    with pytest.raises(ValueError):
        load_pack(pack_id)


def test_pack_with_a_wrong_template_is_refused(tmp_path):
    text = (PACK_DIR / "cruise.v1.toml").read_text(encoding="utf-8")
    text = text.replace('id = "cruise.v1"', 'id = "broken.v1"')
    text = text.replace("The {0} was in the {1}.", "The {0} was in.")  # the {1} slot is missing
    (tmp_path / "broken.v1.toml").write_text(text, encoding="utf-8")
    with pytest.raises(ValueError, match="clue template 'at'"):
        load_pack("broken.v1", tmp_path)


def test_solver_needs_enough_facts_and_ignores_none():
    assert len(solve(MYSTERY, [])) == 5 * 5 * 5
    facts = [
        ("not_culprit", "Purser"),
        ("not_culprit", "Captain"),
        ("not_culprit", "Chef"),
        ("not_culprit", "Pianist"),
        ("at", "Steward", "Bridge"),
        ("carried", "Steward", "Rope"),
    ]
    assert solve(MYSTERY, facts) == {Answer("Steward", "Bridge", "Rope")}


def test_a_contradiction_leaves_no_answer():
    facts = [("at", "Chef", "Galley"), ("not_at", "Chef", "Galley")]
    assert solve(MYSTERY, facts) == set()


@pytest.mark.parametrize(
    ("fact", "reason"),
    [
        (("stole", "Chef"), "unknown fact kind"),
        (("at", "Chef"), "takes 2 name"),
        (("at", "Galley", "Chef"), "not on the board in that slot"),
        (("not_weapon", "Chef"), "not on the board in that slot"),
    ],
)
def test_fact_problem_names_what_is_wrong(fact, reason):
    assert reason in fact_problem(MYSTERY, fact)
    with pytest.raises(ValueError, match=reason):
        solve(MYSTERY, [fact])


def test_boxes_are_assigned_so_each_clue_holds_its_letter():
    clues = ["The Chef was in the Galley.", "The Captain carried the Rope.", "Nothing at all."]
    boxes = assign_boxes("CAT", clues, Random(1))
    assert boxes is not None and len(set(boxes)) == 3
    letters = "CAT"
    for clue, box in zip(clues, boxes, strict=True):
        assert letters[box] in clue.upper()
    assert boxes == assign_boxes("CAT", clues, Random(1))  # the same seed gives the same boxes


def test_boxes_fail_when_two_puzzles_can_only_use_one_box():
    assert assign_boxes("QA", ["a a a", "a a"], Random(1)) is None
    assert stuck_letters("QA", ["a a a", "a a"]) == ["Q"]


def test_eras_pack_loads_and_words_the_listing_for_eras_not_ports():
    pack = load_pack("eras.v1").pack
    assert pack.narrative is not None and pack.pages.listing_settings == "Eras"
    assert "helm" not in pack.narrative.place_tags  # ship props would look odd in a castle
