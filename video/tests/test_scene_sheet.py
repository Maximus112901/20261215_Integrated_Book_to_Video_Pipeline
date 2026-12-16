import json

import pytest
from test_case_episode import case_book, document, screens, timings  # noqa: F401

from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.case_spec import parse_case_spec, retold_sources
from kdp_longform.application.scene_sheet import sheet_text
from kdp_longform.application.scenes import scenes_of
from kdp_longform.domain.settings import NarrationSettings


@pytest.fixture(scope="module")
def voiced(case_book, document, timings, screens, settings):  # noqa: F811
    spec = parse_case_spec(json.dumps(document), case_book)
    voice = Voiceover(NarrationSettings(0.5, 0.4, 0.5, 0.5), lambda text: 1.0)
    return plan_case_episode(spec, case_book, timings, screens, settings, voice)


def _sections(case_book, document, voiced):  # noqa: F811
    mystery, puzzles = find_mystery(case_book, document["mystery"])
    text = sheet_text(
        json.dumps(document), voiced, scenes_of(voiced), retold_sources(mystery, puzzles)
    )
    return {part.split("\n", 1)[0]: part for part in text.split("\n## ")[1:]}


def test_each_scene_names_the_keys_that_change_it(case_book, document, voiced):  # noqa: F811
    sections = _sections(case_book, document, voiced)
    by_title = {heading.split(". ", 1)[1]: body for heading, body in sections.items()}
    assert len(sections) == len(voiced.chapters)
    assert "`rounds[0]`" in by_title["Puzzle 1"] and "`retold.beat_1`" in by_title["Puzzle 1"]
    assert "`lines.board`" in by_title["Case board"]
    assert "`lines.hint_1`" in by_title["Hint 1"]
    assert "pack text, replaced by retold.hint_1" in by_title["Hint 1"]
    assert "`lines.outro`" in list(by_title.values())[-1]


def test_a_spoken_line_of_the_spec_shows_its_key(case_book, document, voiced):  # noqa: F811
    text = "".join(_sections(case_book, document, voiced).values())
    assert "| lines.outro | Dummy outro line. |" in text
