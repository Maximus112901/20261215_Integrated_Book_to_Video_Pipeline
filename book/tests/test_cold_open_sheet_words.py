"""A case's own names, and the victim the book printed, do not fail a cold open sheet."""

from puzzlebook.cold_open import sheet_problems
from puzzlebook.video_pack_checks import _fact_problems

VALUE = {
    "suspects": ["Niece", "Vicar"],
    "places": ["Music Room"],
    "items": ["Lozenge"],
    "solution": {"culprit": "Niece", "place": "Music Room", "item": "Lozenge"},
    "prologue": {"victim": "Sir Gideon, your host", "time": "Teatime"},
    "opening": "Sir Gideon sways.",
    "reveal": "",
}


def test_a_room_name_and_the_printed_victim_pass():
    text = "VICTIM: Sir Gideon, your host\nLOCATION: Music Room\nTIME: Teatime\n"
    problems = "; ".join(sheet_problems(text, VALUE, 1))
    assert "production word" not in problems
    assert "VICTIM is not" not in problems


def test_a_production_word_outside_a_case_name_is_still_refused():
    problems = sheet_problems("LOCATION: Music Room\nTIME: the music swells\n", VALUE, 1)
    assert "the sheet holds a production word: music" in problems


def test_a_ruling_out_pair_may_hold_one_half_of_the_answer_but_not_both():
    value = {
        "items": ["Tonic", "Ladle"],
        "methods": ["Dosing", "Warming"],
        "motives": [],
        "windows": [],
        "solution": {"item": "Tonic", "method": "Dosing"},
    }

    def problems(names):
        fact = {"fact": "not_method", "names": names}
        return _fact_problems("puzzle 1", value, fact, " ".join(names))

    assert problems(["Tonic", "Warming"]) == []
    assert "names the solution" in problems(["Tonic", "Dosing"])[0]
