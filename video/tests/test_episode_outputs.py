"""The script and the round list beside chapters.txt (docs/plans/spotlight-case-format.md)."""

import copy
import json
from dataclasses import replace
from pathlib import Path

import pytest

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import Voiceover, plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.chapters import format_timestamp
from kdp_longform.application.episode_outputs import round_list, round_list_text, script_text
from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.domain.narration import Line
from kdp_longform.domain.settings import NarrationSettings
from kdp_longform.infrastructure.config import (
    load_case_episode,
    load_case_profile,
    load_video_settings,
)

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = ROOT / "tests" / "fixtures" / "video_pack" / "story_v2.video_pack.json"
TIMING = NarrationSettings(lead_s=0.5, gap_s=0.3, tail_s=0.5, nudge_at=0.5)


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def episode(case_book):
    timings, video = load_case_profile(PROFILE), load_video_settings(ROOT / "config/video.toml")
    screens = replace(
        load_case_episode(PROFILE),
        spotlights_per_puzzle=2,
        odd_one_out_after_puzzles=(2,),
        leftover_guess_puzzles=(2,),
        coordinate_after_puzzles=(2,),
    )
    draft = draft_case_episode(
        case_book, 1, timings, screens, video, episode_id="case-001", seed=2,
        audience="general", style_id="cozy_mystery",
    )  # fmt: skip
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": {"text": "Dummy outro line.", "pause_after_ms": 250}}
    data["lines"]["intro"] = {"text": "Good evening.", "speed": 0.95, "pause_after_ms": 500}
    for choice in data["rounds"]:
        choice["lines"] = {}
        for spotlight in choice.get("spotlights", []):
            spotlight["lines"] = {}
    data["rounds"][0]["spotlights"][0]["lines"] = {"prompt": "Find the first one."}
    for item in data["breaks"]:
        item["lines"] = {}
    spec = parse_case_spec(json.dumps(copy.deepcopy(data)), case_book)
    voice = Voiceover(TIMING, lambda text: 2.0)
    return plan_case_episode(spec, case_book, timings, screens, video, voice), spec


def test_the_script_lists_every_line_with_its_markers(episode):
    plan, _ = episode
    rows = script_text(plan).splitlines()
    assert len(rows) == len(plan.cues)
    assert [row.split(" | ")[0] for row in rows] == [f"L{i:03d}" for i in range(1, len(rows) + 1)]
    intro = next(row for row in rows if row.endswith("| Good evening."))
    assert intro.split(" | ")[2:4] == ["speed 0.95", "pause 500 ms"]
    plain = next(row for row in rows if row.endswith("| Find the first one."))
    assert plain.split(" | ")[2:4] == ["speed default", "pause 0 ms"]
    outro = next(row for row in rows if row.endswith("| Dummy outro line."))
    assert outro.split(" | ")[2:4] == ["speed default", "pause 250 ms"]
    # The start times are the cues' own, in video order.
    starts = [row.split(" | ")[1] for row in rows]
    assert starts == [format_timestamp(cue.start_s) for cue in plan.cues]
    assert starts == sorted(starts, key=lambda stamp: [int(x) for x in stamp.split(":")])
    assert any(isinstance(cue.text, Line) for cue in plan.cues)


def test_the_round_list_matches_the_plan_and_the_pack(episode, case_book):
    plan, spec = episode
    everything = round_list(plan)
    # The board after each puzzle shows one clue more (ADR 0021).
    updates = [entry for entry in everything if entry["type"] == "board_update"]
    assert [entry["clues"] for entry in updates] == list(range(1, len(spec.rounds) + 1))
    entries = [entry for entry in everything if entry["type"] not in ("board_update", "roadmap")]
    assert [entry["type"] for entry in entries] == [
        "puzzle",
        "puzzle",
        "odd_one_out",
        "coordinate",
        "puzzle",
        "case_board",
        "solution",
    ]
    starts = {chapter.title: chapter.start_s for chapter in plan.chapters}
    assert entries[-2]["start_s"] == pytest.approx(starts["Case board"])
    assert entries[-2]["clues"] == len(spec.rounds)
    assert entries[0]["start_s"] == pytest.approx(starts["Puzzle 1"])
    assert entries[2]["start_s"] == pytest.approx(starts["Odd one out"])
    assert entries[3]["start_s"] == pytest.approx(starts["Coordinate round"])
    for entry, choice, puzzle in zip(entries[:2], spec.rounds, case_book.puzzles, strict=False):
        grid = next(g for g in puzzle.grids if g.grid_id == choice.grid_id)
        assert entry["grid_id"] == choice.grid_id and entry["size"] == grid.size
        words = [item["target"] for item in entry["spotlights"]] + entry["sweep"]
        assert sorted(words) == sorted(w for w in puzzle.words if w != puzzle.case.missing_word)
        for item in entry["spotlights"]:
            where = item["placement"]
            placement = next(p for p in grid.placements if p.display == item["target"])
            assert where == {"row": placement.row, "col": placement.col, "dr": placement.dr,
                             "dc": placement.dc}  # fmt: skip
            assert item["timing_s"]["countdown"] == 10
    assert "leftover_guess_s" in entries[1] and "leftover_guess_s" not in entries[0]
    assert entries[3]["answer"].startswith("Row ")
    assert entries[2]["odd_one"] in entries[2]["options"]


def test_the_round_list_keeps_the_clue_and_the_missing_word_secret(episode, case_book):
    plan, _ = episode
    text = round_list_text(plan)
    json.loads(text)
    for puzzle in case_book.puzzles:
        assert puzzle.case.missing_word not in text
        assert puzzle.case.clue not in text
