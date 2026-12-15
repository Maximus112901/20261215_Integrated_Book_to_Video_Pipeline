"""The killer's POV cold open (ADR 0023): timing, the mask rule, the puppet, the spec block,
and Run B's full-video integration (planner, round list, release checks, audio spans)."""

import json
import math
from dataclasses import replace
from itertools import pairwise
from pathlib import Path

import pytest
from pack_contract.errors import PackError
from pack_contract.pack_parser import parse_pack
from pack_contract.story import Mystery, Solution
from pack_fixtures import PACKS

from kdp_longform.application.case_drafter import draft_case_episode
from kdp_longform.application.case_planner import plan_case_episode
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.cold_open_check import cold_open_checks
from kdp_longform.application.cold_open_facts import parse_cold_open_facts
from kdp_longform.application.episode_outputs import cold_open_scene, round_list
from kdp_longform.application.pov_cold_open_block import word_count
from kdp_longform.application.release_qa import FAIL, PASS
from kdp_longform.domain.cold_open_mask import MASKED_SHOWS, check_mask, unshared_traits
from kdp_longform.domain.cold_open_plan import FLASH, MASKED, UNMASKED
from kdp_longform.domain.cold_open_puppet import (
    GRIN,
    GRIN_STEPS,
    NEUTRAL,
    void_box,
    void_pose,
)
from kdp_longform.domain.cold_open_timeline import (
    VOID_BEATS,
    fist_s,
    grin_start_s,
    heartbeats,
    location_card_line,
    place_lines,
    pov_beats,
    pov_length_s,
    reading_s,
    sound_cues,
)
from kdp_longform.domain.errors import PlanError
from kdp_longform.infrastructure.audio_mixer import pov_spans
from kdp_longform.infrastructure.config import load_case_episode, load_case_profile

ROOT = Path(__file__).resolve().parents[1]
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
PACK = PACKS / "story_v2.video_pack.json"
# The ADR 0022 silhouette block, kept only to prove it is now refused (Run B).
OLD_BLOCK = {
    "victim_caption": "Closing time at the old bakery.",
    "victim_prop": "lamp",
    "two_meaning_line": "Someone knew this room well.",
    "detective_line": "You saw it happen. You did not see who.",
    "planted_detail": "Ladle",
    "silhouette_detail": "prop",
}


@pytest.fixture(scope="module")
def case_book():
    return parse_pack(
        PACK.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="module")
def screens():
    return load_case_episode(PROFILE)


@pytest.fixture(scope="module")
def document(case_book, screens, settings):
    draft = draft_case_episode(
        case_book,
        1,
        load_case_profile(PROFILE),
        screens,
        settings,
        episode_id="case-001",
        seed=0,
        audience="general",
        style_id="cozy_mystery",
    )
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {
        "outro": "Dummy outro line.",
        "cold_open": "Who did the murder?",
        "proof": "Every clue is on screen.",
        "plan": "Puzzles first, then the reveal.",
    }
    for choice in data["rounds"]:
        choice["lines"] = {}

    def filled(value, written=None):
        written = [] if written is None else written
        if isinstance(value, dict):
            return {key: filled(item, written) for key, item in value.items()}
        if isinstance(value, list):
            return [filled(item, written) for item in value]
        if isinstance(value, str) and value.startswith("TODO:"):
            written.append(value)
            return f"Dummy line {len(written)}."
        return value

    return filled(data)


SHEET = (Path(__file__).parent / "fixtures" / "cold_open" / "case-003-cold-open.md").read_text(
    encoding="utf-8"
)
MYSTERY = Mystery(
    3,
    "mill",
    "Fenwick",
    ("Miller", "Carter", "Weaver", "Travelling Fiddler", "Retired Clerk"),
    ("Grain Loft",),
    ("Iron Hook",),
    Solution("Retired Clerk", "Grain Loft", "Iron Hook"),
    (),
    (),
    (),
)
LINES = (
    (1, "Still walking the halls... at this hour?"),
    (2, "No. Not down here. Not now."),
    (3, "I didn't mean..."),
    (5, "Breathe. Think. What now?"),
    (6, "Road shut. Nobody leaves."),
    (7, "Unless... the keys point elsewhere."),
)


@pytest.fixture
def pov(settings):
    return settings.pov_cold_open


# ----- timing -----


def test_the_beats_follow_config_and_the_total_is_35_to_45_s(pov):
    beats = pov_beats(pov)
    assert [beat.number for beat in beats] == list(range(8))
    assert [round(beat.length_s, 6) for beat in beats] == list(pov.beat_s)
    assert all(after.start_s == before.end_s for before, after in pairwise(beats))
    assert 35 <= pov_length_s(pov) <= 45
    assert pov_length_s(pov) == pytest.approx(sum(pov.beat_s) + pov.silence_s + pov.sting_s)


def test_each_line_stays_long_enough_to_read_twice_after_typing(pov):
    for line in place_lines(LINES, pov):
        assert line.hold_end_s - line.type_end_s == pytest.approx(1.2 + 0.06 * len(line.text))
        assert line.hold_end_s <= pov_beats(pov)[line.beat].end_s
        assert line.type_start_s == pytest.approx(pov_beats(pov)[line.beat].start_s + 0.3)


def test_reading_time_is_the_brief_s_rule(pov):
    assert reading_s("x" * 10, pov) == pytest.approx(1.8)


def test_a_line_that_does_not_fit_its_beat_names_itself(pov):
    long = "Every single word here is long, slow and far too much"
    with pytest.raises(PlanError, match="beat 5.*far too much"):
        place_lines(((5, long),), pov)


def test_each_character_appears_in_order_while_typing(pov):
    (line,) = place_lines(((2, "No. Not now."),), pov)
    times = line.char_times()
    assert len(times) == len(line.text)
    assert times[0] == line.type_start_s and times[-1] < line.type_end_s
    assert list(times) == sorted(times)


def test_the_heartbeat_speeds_up_from_beat_2_to_beat_5_and_stops_for_beat_6(pov):
    beats = pov_beats(pov)
    times = heartbeats(pov)

    def gap(number):
        inside = [at for at in times if beats[number].start_s <= at < beats[number].end_s]
        return min(b - a for a, b in pairwise(inside))

    assert gap(2) > gap(3) > gap(4) > gap(5)
    assert not [at for at in times if beats[6].start_s <= at]


def test_every_cue_falls_in_its_beat(pov):
    beats = pov_beats(pov)
    lines = place_lines(LINES, pov)
    cues = sound_cues(pov, lines, "Grain Loft · around 3:40 AM")

    def beat_of(name):
        # A cue at a beat's end belongs to that beat only for the last one (the cut to black).
        return {
            max(beat.number for beat in beats if beat.start_s <= cue.start_s)
            for cue in cues
            if cue.sound == name
        }

    assert beat_of("creak") == {1}
    assert beat_of("sting") == {2}
    assert beat_of("thud") == {3} and beat_of("fall") == {3}
    assert beat_of("hit") == {6, 7}  # the fist, then the cut to black
    assert beat_of("motif") == {7}
    sting = next(cue for cue in cues if cue.sound == "title_sting")
    assert sting.start_s == pytest.approx(sum(pov.beat_s) + pov.silence_s)
    letters = sum(1 for _beat, text in LINES for char in text if not char.isspace())
    card = sum(1 for char in "Grain Loft · around 3:40 AM" if not char.isspace())
    assert sum(cue.sound == "blip" for cue in cues) == letters + card
    assert [cue.start_s for cue in cues] == sorted(cue.start_s for cue in cues)


def test_the_location_card_types_within_beat_0(pov):
    card = location_card_line("Grain Loft · around 3:40 AM", pov)
    assert card.type_end_s < pov.beat_s[0]
    with pytest.raises(PlanError, match="location card"):
        location_card_line("x" * 200, pov)


# ----- mask -----


def test_the_clerk_shows_only_shared_traits():
    facts = parse_cold_open_facts(SHEET, MYSTERY)
    assert unshared_traits(facts) == ()
    check_mask(facts)


def test_a_masked_frame_may_not_show_a_trait_that_is_not_shared():
    text = SHEET.replace(
        "SHARED_TRAITS: average height, medium build,", "SHARED_TRAITS: average height,"
    )
    facts = parse_cold_open_facts(text, MYSTERY)
    assert unshared_traits(facts) == ("build: medium build",)
    with pytest.raises(PlanError, match="build: medium build"):
        check_mask(facts)


def test_the_rim_lit_sleeves_of_beat_4_show_only_a_shared_clothing_shape():
    assert MASKED_SHOWS[4] == ("clothing shape",)
    text = SHEET.replace(
        "SHARED_TRAITS: average height, medium build, no hat, hip-length top over straight "
        "trousers, no prop",
        "SHARED_TRAITS: average height, medium build, no hat, no prop",
    )
    facts = parse_cold_open_facts(text, MYSTERY)
    with pytest.raises(PlanError, match="clothing shape: hip-length top"):
        check_mask(facts)


def test_hair_hat_height_and_props_never_show_masked():
    shown = {part for parts in MASKED_SHOWS.values() for part in parts}
    assert shown == {"build", "clothing shape"}


# ----- the void figure -----


def test_the_three_void_beats_share_one_box(pov):
    boxes = {number: void_box((0, 0, 1024, 1536), 1920, 1080, pov) for number in VOID_BEATS}
    assert len(set(boxes.values())) == 1
    box = boxes[5]
    assert box.x + box.w / 2 == pytest.approx(960)
    assert box.h == pytest.approx(1080 * pov.void_height)


def test_shock_breathes_about_four_times_a_second(pov):
    start = pov_beats(pov)[5].start_s
    lifts = [void_pose(start + i / 300, pov).lift for i in range(300)]
    # A full breath is one return to zero lift.
    rests = sum(1 for before, after in pairwise(lifts) if before < 0 and after >= -0.05)
    assert 3 <= rests <= 5
    assert void_pose(start + 0.1, pov).picks["mouth"] == "mouth_open"
    shakes = {round(void_pose(start + i / 97, pov).turns["forearm_left"], 3) for i in range(97)}
    assert len(shakes) > 5  # the hands tremble


def test_beat_6_turns_the_head_and_raises_a_fist_on_the_hit(pov):
    beat = pov_beats(pov)[6]
    early = void_pose(beat.start_s + 0.2 * beat.length_s, pov)
    assert early.turns["head"] < 0 and "hand_right" not in early.picks
    after = void_pose(fist_s(pov) + 0.2, pov)
    assert after.picks["hand_right"] == "hand_right_fist"
    assert after.turns["arm_right"] == pytest.approx(40.0)
    assert void_pose(beat.start_s + 0.5 * beat.length_s, pov).turns["head"] == pytest.approx(0)


def test_beat_7_holds_still_then_steps_to_the_grin(pov):
    start = pov_beats(pov)[7].start_s
    still = [void_pose(start + i * 0.05, pov) for i in range(10)]
    assert all(pose == still[0] for pose in still) and still[0].picks["mouth"] == NEUTRAL
    mouths = [void_pose(grin_start_s(pov) + i * pov.grin_step_s + 0.01, pov) for i in range(4)]
    assert [pose.picks["mouth"] for pose in mouths] == [*GRIN_STEPS, GRIN]
    assert len(GRIN_STEPS) == 3


def test_the_void_figure_shows_only_in_the_triptych(pov):
    with pytest.raises(ValueError, match="beats 5 to 7"):
        void_pose(1.0, pov)


# ----- the spec block -----


BLOCK = {
    "lines": [{"beat": beat, "text": text} for beat, text in LINES],
    "detective_line": "Someone in this inn tried to frame an innocent. Let's catch them.",
}


def _with(document, **changes):  # noqa: F811
    data = json.loads(json.dumps(document))
    data["pov_cold_open"] = {**BLOCK, **changes}
    return data


def test_a_valid_block_is_read(case_book, document):  # noqa: F811
    spec = parse_case_spec(json.dumps(_with(document)), case_book)
    assert spec.pov_cold_open.lines == LINES
    assert spec.pov_cold_open.detective_line == BLOCK["detective_line"]
    assert parse_case_spec(json.dumps(document), case_book).pov_cold_open is None


def test_a_block_with_a_line_for_every_beat_is_read(case_book, document):  # noqa: F811
    every = (*LINES[:3], (4, "What have I done?"), *LINES[3:])
    data = _with(document, lines=[{"beat": beat, "text": text} for beat, text in every])
    assert parse_case_spec(json.dumps(data), case_book).pov_cold_open.lines == every


def lines_of(*pairs):
    return [{"beat": beat, "text": text} for beat, text in pairs]


@pytest.mark.parametrize(
    ("change", "expected"),
    [
        ({"extra": 1}, "extra"),
        ({"lines": lines_of(*LINES[:4])}, "not 5 to 7"),
        ({"lines": lines_of(*LINES, (7, "One more thought."))}, "one line at most"),
        ({"lines": [*BLOCK["lines"][:5], {"beat": 7, "text": "x", "y": 1}]}, "y"),
        ({"lines": lines_of(*LINES[:5], (7, "Go."))}, "1 words, not 2 to 8"),
        ({"lines": lines_of(*LINES[:5], (7, "one two three four five six seven eight nine"))}, "9"),
        ({"lines": lines_of(*LINES[:5], (8, "Too late now."))}, "beat"),
        ({"lines": lines_of(*LINES[:5], (7, "Blame the Baker."))}, "names a suspect"),
        ({"lines": lines_of(*LINES[:5], (7, "She saw nothing."))}, "gender"),
        ({"lines": lines_of(*LINES[:5], (7, "The knife is hidden."))}, "harm"),
        ({"detective_line": "The Painter did it."}, "names a suspect"),
        ({"lines": lines_of(*reversed(LINES))}, "beat order"),
    ],
)
def test_a_bad_block_is_refused(case_book, document, change, expected):  # noqa: F811
    with pytest.raises(PackError, match=expected):
        parse_case_spec(json.dumps(_with(document, **change)), case_book)


def test_a_legacy_silhouette_block_is_refused(case_book, document):  # noqa: F811
    data = _with(document)
    data["cold_open"] = OLD_BLOCK
    with pytest.raises(PackError, match="silhouette cold open is removed"):
        parse_case_spec(json.dumps(data), case_book)


def test_words_are_counted_without_bare_ellipses():
    assert word_count("Unless... ... they saw") == 3
    assert word_count("What do I do. What do I DO.") == 8


def test_settings_are_tunable(pov):
    slower = replace(pov, type_chars_per_s=5.0)
    with pytest.raises(PlanError):
        place_lines(LINES, slower)
    assert math.isclose(pov_length_s(pov), 36.5)


# ----- sound -----


def test_make_sounds_writes_every_cue_sound_with_a_licence(tmp_path, pov):
    from kdp_longform.domain.cold_open_timeline import SOUNDS
    from kdp_longform.infrastructure.config import load_audio_settings
    from kdp_longform.infrastructure.licensed_files import LicensedFolder
    from kdp_longform.infrastructure.sound_maker import COLD_OPEN_SOUNDS, make_sounds

    audio = load_audio_settings(Path(__file__).parents[1] / "config" / "audio.toml")
    make_sounds(tmp_path, audio.mix)
    folder = LicensedFolder(tmp_path / "cold_open")
    assert set(COLD_OPEN_SOUNDS) == set(SOUNDS) == set(audio.cold_open_mix.gains_db)
    for name in SOUNDS:
        assert folder.path(f"{name}.wav").stat().st_size > 1000
    cues = sound_cues(pov, place_lines(LINES, pov), "Grain Loft")
    assert {cue.sound for cue in cues} == set(SOUNDS)


# ----- Run B: the full video -----

# Fixture mystery 1 of story_v2: Baker, Captain (the culprit), Painter; Cellar, Anchor.
SILHOUETTES = (
    "SUSPECT_SILHOUETTES:\n"
    "- Baker: average height, medium build, short straight hair, no hat, "
    "hip-length top over straight trousers, no prop\n"
    "- Captain: average height, medium build, short straight hair, no hat, "
    "hip-length top over straight trousers, no prop\n"
    "- Painter: average height, medium build, short straight hair, no hat, "
    "hip-length top over straight trousers, no prop\n"
)
SHARED = (
    "SHARED_TRAITS: average height, medium build, no hat, "
    "hip-length top over straight trousers, no prop\n"
)
CULPRIT_SHEET = (
    "TYPE: culprit\n"
    "VICTIM: visiting buyer\n"
    "LOCATION: Cellar\n"
    "TIME: late (added)\n"
    "WEAPON_OR_OBJECT: Anchor\n"
    "CULPRIT: Captain\n"
    "POV_FIGURE: Captain\n"
    "FRAME_TARGET: Baker (added)\n"
    "MOTIVE_MOMENT: A forged tally threatened to surface. (added)\n"
    "REACTION_SHOCK: Frozen by the stairs, staring at the still visiting buyer. (added)\n"
    "REACTION_CURSE: Rain has flooded the lane, so nobody can leave before morning. (added)\n"
    "REACTION_PLAN: Point everyone at the Baker, who carries the cellar keys. (added)\n"
    + SILHOUETTES
    + SHARED
    + "PLANTED_CLUE: a candle stub on a Cellar beam\n"
)
FAKE_OUT_SHEET = (
    CULPRIT_SHEET.replace("TYPE: culprit", "TYPE: fake_out")
    .replace("POV_FIGURE: Captain", "POV_FIGURE: Baker (added)")
    .replace("FRAME_TARGET: Baker (added)", "FRAME_TARGET: Painter (added)")
    .replace(
        "MOTIVE_MOMENT: A forged tally threatened to surface. (added)",
        "MOTIVE_MOMENT: The Baker carried the lantern down because the cellar door stuck. (added)",
    )
)


@pytest.fixture(scope="module")
def pov_spec(case_book, document):
    return parse_case_spec(json.dumps(_with(document)), case_book)


@pytest.fixture(scope="module")
def pov_facts_m1(case_book):
    return parse_cold_open_facts(CULPRIT_SHEET, case_book.story.mystery(1))


@pytest.fixture(scope="module")
def pov_plan(case_book, pov_spec, screens, settings, pov_facts_m1):
    return plan_case_episode(
        pov_spec,
        case_book,
        load_case_profile(PROFILE),
        screens,
        settings,
        pov_facts=pov_facts_m1,
    )


def _pov_modes(plan):
    return [
        segment.pov_cold_open.mode
        for segment in plan.segments
        if segment.kind == "pov_cold_open" and segment.pov_cold_open is not None
    ]


def test_the_video_opens_masked_flashes_midway_and_replays_unmasked(pov_plan, settings, pov):
    assert _pov_modes(pov_plan) == [MASKED, FLASH, UNMASKED]
    opening = pov_plan.segments[0]
    assert opening.kind == "pov_cold_open" and opening.pov_cold_open.mode == MASKED
    assert opening.frames == round(pov_length_s(pov) * settings.stage.fps)
    rounds = round_list(pov_plan)
    modes = [entry.get("mode") for entry in rounds if entry.get("type") == "cold_open"]
    assert modes == [MASKED, FLASH, UNMASKED]
    kinds = [
        getattr(segment.round_plan, "kind", "puzzle")
        for segment in pov_plan.segments
        if segment.round_plan is not None and segment.start_frame == 0
    ]
    puzzles = [i for i, kind in enumerate(kinds) if kind == "puzzle"]
    middle = puzzles[(len(puzzles) + 1) // 2 - 1]
    assert kinds.index("solution") > middle
    boards = [
        segment.round_plan
        for segment in pov_plan.segments
        if segment.round_plan is not None and getattr(segment.round_plan, "kind", "") == "board"
    ]
    assert boards and all(board.pov_cold_open is not None for board in boards)


def test_the_masked_open_carries_names_traits_and_a_fair_fit(pov_plan, pov):
    found = cold_open_scene(pov_plan)
    assert found is not None
    start_s, cold = found
    assert start_s == 0.0
    assert cold.pov_figure == "Captain" and cold.frame_target == "Baker"
    assert cold.kind == "culprit" and cold.caption == ""
    assert cold.fits == 3 and cold.shared_traits == (
        "average height",
        "medium build",
        "no hat",
        "hip-length top over straight trousers",
        "no prop",
    )
    assert cold.duration_s == pytest.approx(pov_length_s(pov))


def test_the_detective_line_heads_the_roadmap_speech(
    case_book, pov_spec, screens, settings, pov_facts_m1
):
    from kdp_longform.application.case_planner import Voiceover
    from kdp_longform.infrastructure.config import load_audio_settings

    narration = load_audio_settings(ROOT / "config" / "audio.toml").narration
    spoken = plan_case_episode(
        pov_spec,
        case_book,
        load_case_profile(PROFILE),
        screens,
        settings,
        Voiceover(narration, lambda text: 1.0),
        pov_facts=pov_facts_m1,
    )
    starts = {cue.text: cue.start_s for cue in spoken.cues}
    detective = pov_spec.pov_cold_open.detective_line
    cold_end = pov_length_s(settings.pov_cold_open)
    assert starts[detective] >= cold_end
    # First on the roadmap: before the welcome line that follows it.
    after = [text for text, start in starts.items() if start > starts[detective]]
    assert after and min(starts[text] for text in after) > starts[detective]
    rounds = round_list(spoken)
    first_puzzle = next(entry for entry in rounds if entry["type"] == "puzzle")
    assert first_puzzle["start_s"] <= 80.0


def test_a_pov_spec_without_its_fact_sheet_stops_the_plan(case_book, pov_spec, screens, settings):
    with pytest.raises(PlanError, match="fact sheet"):
        plan_case_episode(pov_spec, case_book, load_case_profile(PROFILE), screens, settings)


def test_the_round_list_holds_counts_and_never_the_figure(pov_plan):
    rounds = round_list(pov_plan)
    scene = next(entry for entry in rounds if entry.get("mode") == MASKED)
    assert scene["fits"] == 3 and scene["kind"] == "culprit"
    cold_entries = [entry for entry in rounds if entry["type"] == "cold_open"]
    assert "Captain" not in json.dumps(cold_entries)
    board = next(entry for entry in rounds if entry["type"] == "case_board")
    assert board["cold_open_card"] is True


def _statuses(checks):
    return {check.name: check.status for check in checks}


def test_a_good_pov_cold_open_passes_every_release_check(pov_plan, pov_spec, settings):
    checks = cold_open_checks(
        pov_spec.pov_cold_open, round_list(pov_plan), 3, settings.pov_cold_open, 80.0
    )
    assert set(_statuses(checks).values()) == {PASS}


def test_a_late_first_puzzle_and_a_missing_replay_fail(pov_plan, pov_spec, settings):
    rounds = round_list(pov_plan)
    late = cold_open_checks(pov_spec.pov_cold_open, rounds, 3, settings.pov_cold_open, 1.0)
    assert _statuses(late)["First puzzle in time"] == FAIL
    trimmed = [entry for entry in rounds if entry.get("mode") != UNMASKED]
    checks = cold_open_checks(pov_spec.pov_cold_open, trimmed, 3, settings.pov_cold_open, 80.0)
    assert _statuses(checks)["Cold open return visits"] == FAIL


def test_a_fake_out_replay_ends_on_its_caption(case_book, document, screens, settings, pov):
    spec = parse_case_spec(json.dumps(_with(document)), case_book)
    facts = parse_cold_open_facts(FAKE_OUT_SHEET, case_book.story.mystery(1))
    plan = plan_case_episode(
        spec, case_book, load_case_profile(PROFILE), screens, settings, pov_facts=facts
    )
    captions = [
        segment.round_plan
        for segment in plan.segments
        if segment.round_plan is not None
        and getattr(segment.round_plan, "kind", "") == "pov_caption"
    ]
    assert len(captions) == 1
    assert captions[0].text.startswith("The Baker carried the lantern")
    assert captions[0].duration_s == pytest.approx(settings.pov_cold_open.caption_s)
    entries = round_list(plan)
    caption_entry = next(entry for entry in entries if entry["type"] == "cold_open_caption")
    assert caption_entry["caption"] == captions[0].text
    checks = cold_open_checks(spec.pov_cold_open, entries, 3, settings.pov_cold_open, 80.0)
    assert _statuses(checks)["Cold open return visits"] == PASS


def test_the_audio_spans_cover_the_opening_and_the_replay_but_not_the_flash(pov_plan, pov):
    spans = pov_spans(pov_plan)
    assert len(spans) == 2
    assert spans[0][0] == 0.0
    assert spans[0][1] == pytest.approx(pov_length_s(pov), abs=0.05)
    assert spans[1][0] > spans[0][1]
    flash_start = next(
        entry["start_s"] for entry in round_list(pov_plan) if entry.get("mode") == FLASH
    )
    assert all(not (start <= flash_start < end) for start, end in spans)
