"""Art in the frames: the library, the safe zone, determinism and motion (ADR 0010).

Everything draws from synthetic art under tests/fixtures/art. No MP4 is rendered here.
"""

import json
from dataclasses import replace

import pytest
from art_data import PACK, ROOT, make_art_book
from PIL import ImageChops

from kdp_longform.application.art_raster import Raster
from kdp_longform.application.case_planner import plan_case_episode
from kdp_longform.application.case_round import plan_case_round
from kdp_longform.application.case_spec import parse_case_spec
from kdp_longform.application.quiz_planner import plan_episode
from kdp_longform.domain.art import ArtImage, ArtSet
from kdp_longform.domain.case_screen import CaseScreenPlan
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.layout import (
    build_layout,
    build_screen_layout,
    bumper_strip_box,
    safe_zone_violations,
)
from kdp_longform.domain.settings import Rect
from kdp_longform.infrastructure.art_library import build_art
from kdp_longform.infrastructure.art_licences import ArtLicenceError
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.bumper_composer import BumperComposer
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.config import load_case_episode, load_case_profile
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.pillow_composer import RoundComposer
from kdp_longform.infrastructure.pymupdf_rasteriser import PyMuPdfRasteriser
from kdp_longform.infrastructure.screen_composer import ScreenComposer

PROFILE = ROOT / "config" / "profiles" / "case_file.toml"
BADGE = "From: Synthetic Case Book on Amazon"


@pytest.fixture
def art_book(tmp_path):
    folder, book = make_art_book(tmp_path)
    return tmp_path, folder, book


@pytest.fixture
def built(art_book, settings):
    tmp_path, folder, book = art_book
    rasteriser = PyMuPdfRasteriser(tmp_path / "cache" / "raster")
    return build_art(book, folder, settings, rasteriser)


@pytest.fixture
def fonts(font_folder):
    return FontRegistry(font_folder)


# ----- the library -----


def test_the_library_rasterises_scenes_and_the_cover(built, art_book, settings):
    art = built.art
    assert built.notes == ()
    assert len(art.scenes) == 1 and art.cover is not None
    assert art.scenes[0].width == round(settings.stage.width * settings.art.raster_scale)
    assert art.scenes[0].source == "assets/case-1.svg"
    assert art.files() == ("assets/case-1.svg", "book/out/synthetic-case/cover.pdf")
    assert art.scene(5) is art.scenes[0]  # scenes repeat when a book has fewer than asked for


def test_art_that_is_off_in_config_draws_nothing(art_book, settings):
    tmp_path, folder, book = art_book
    off = replace(settings, art=replace(settings.art, enabled=False))
    build = build_art(book, folder, off, PyMuPdfRasteriser(tmp_path / "cache"))
    assert build.art is None
    assert not (tmp_path / "cache").exists()  # nothing was read or rasterised


def test_a_scene_that_fails_the_gate_stops_the_render(art_book, settings):
    tmp_path, folder, book = art_book
    (folder / "assets" / "case-1.svg").write_text("<svg/>", encoding="utf-8")
    with pytest.raises(ArtLicenceError, match="sha256"):
        build_art(book, folder, settings, PyMuPdfRasteriser(tmp_path / "cache"))


def test_a_cover_without_a_licence_leaves_the_text_badge_alone(art_book, settings):
    tmp_path, folder, book = art_book
    assets = tuple(
        replace(asset, licence_path=None) if asset.role == "cover_pdf" else asset
        for asset in book.assets
    )
    build = build_art(
        replace(book, assets=assets), folder, settings, PyMuPdfRasteriser(tmp_path / "cache")
    )
    assert build.art is not None and build.art.cover is None
    assert len(build.art.scenes) == 1  # the scenes are still cleared
    assert "text badge only" in build.notes[0] and "null" in build.notes[0]


def test_a_cover_that_fails_its_entry_is_left_out_not_fatal(art_book, settings):
    tmp_path, folder, book = art_book
    record = folder / "assets" / "LICENCES.toml"
    text = record.read_text(encoding="utf-8")
    # Only the cover's own art entry (the second one) loses its clearance.
    head, tail = text.split('file = "cover.svg"')
    record.write_text(head + 'file = "cover.svg"' + tail.replace("true", "false"), encoding="utf-8")
    build = build_art(book, folder, settings, PyMuPdfRasteriser(tmp_path / "cache"))
    assert build.art.cover is None and len(build.art.scenes) == 1
    assert "commercial use" in build.notes[0]


def test_a_book_with_no_art_at_all_gets_none(art_book, settings):
    tmp_path, folder, book = art_book
    build = build_art(
        replace(book, assets=()), folder, settings, PyMuPdfRasteriser(tmp_path / "cache")
    )
    assert build.art is None


# ----- layouts and the safe zone -----


def test_the_layout_without_art_is_the_one_before_art(settings):
    layout = build_layout(settings)
    assert layout.vignette is None
    assert layout.word_bank == Rect(1056, 212, 792, 380)
    assert "vignette" not in layout.boxes()
    assert build_screen_layout(settings).cover is None


def test_every_art_box_is_in_the_safe_zone(settings):
    boxes = {
        **build_layout(settings, True).boxes(),
        **{f"screen_{k}": v for k, v in build_screen_layout(settings, True).boxes().items()},
        "strip": bumper_strip_box(settings),
    }
    assert {"vignette", "screen_cover", "screen_slot1", "screen_slot2", "strip"} <= set(boxes)
    assert safe_zone_violations(boxes, settings) == []


def test_the_word_list_and_the_vignette_do_not_overlap(settings):
    layout = build_layout(settings, True)
    assert not layout.word_bank.intersects(layout.vignette)
    assert layout.vignette.right <= settings.safe_zone.area(settings.stage).right


def test_the_check_finds_an_art_box_in_a_keep_clear_corner(settings):
    layout = build_layout(settings, True)
    corner = settings.safe_zone.keep_clear(settings.stage)[0]
    moved = {"vignette": Rect(corner.x, corner.y, 200, 100)}
    problems = safe_zone_violations({**layout.boxes(), **moved}, settings)
    assert "vignette overlaps a keep-clear box" in problems


def test_a_cover_too_large_for_the_body_breaks_the_check(settings):
    huge = replace(settings, art=replace(settings.art, cover_height=900))
    problems = safe_zone_violations(build_screen_layout(huge, True).boxes(), huge)
    assert any(problem.startswith("cover") for problem in problems)


def test_a_vignette_wider_than_the_panel_breaks_the_check(settings):
    wide = replace(settings, art=replace(settings.art, vignette_w=900))
    problems = safe_zone_violations(build_layout(wide, True).boxes(), wide)
    assert "word_bank has no area" in problems  # no room is left for the word list


# ----- the planner -----


@pytest.fixture
def episode_parts(art_book, settings):
    _, _, book = art_book
    timings, screens = (
        load_case_profile(PROFILE),
        replace(
            load_case_episode(PROFILE),
            spotlights_per_puzzle=0,
            odd_one_out_after_puzzles=(),
            leftover_guess_puzzles=(),
            coordinate_after_puzzles=(),
            who_did_it_s=0.0,
        ),
    )
    from kdp_longform.application.case_drafter import draft_case_episode

    draft = draft_case_episode(
        book, 1, timings, screens, settings, episode_id="case-001", seed=0,
        audience="general", style_id="cozy_mystery",
    )  # fmt: skip
    data = json.loads(draft.text)
    data.update(title="Dummy title", hook="Dummy hook. Not for upload.")
    data["lines"] = {"outro": "Dummy outro line."}
    for choice in data["rounds"]:
        choice["lines"] = {}
    spec = parse_case_spec(json.dumps(data), book)
    return book, spec, timings, screens


def _kinds(plan):
    return [
        s.round_plan.kind for s in plan.segments if s.kind == "case_screen" and s.start_frame == 0
    ]


def test_a_plan_with_a_cover_adds_a_mention_after_the_solution_and_an_end_screen(
    episode_parts, settings
):
    book, spec, timings, screens = episode_parts
    plain = plan_case_episode(spec, book, timings, screens, settings)
    promoted = plan_case_episode(spec, book, timings, screens, settings, promote=True)
    assert "book" not in _kinds(plain) and "end" not in _kinds(plain)
    assert _kinds(promoted).count("book") == 1 and _kinds(promoted)[-1] == "end"
    assert promoted.duration_s == pytest.approx(
        plain.duration_s + settings.art.mention_s + settings.art.end_screen_s, abs=0.2
    )
    assert [c.title for c in promoted.chapters].count("The book") == 1
    # The mention follows the solution, after every puzzle (ADR 0021).
    kinds = [
        s.round_plan.kind
        for s in promoted.segments
        if s.kind == "case_screen" and s.start_frame == 0
    ]
    assert kinds.index("book") == kinds.index("solution") + 1


def test_the_extra_screens_have_no_narration_and_the_cues_do_not_move(episode_parts, settings):
    from kdp_longform.application.case_planner import Voiceover
    from kdp_longform.domain.settings import NarrationSettings

    book, spec, timings, screens = episode_parts
    voice = Voiceover(NarrationSettings(0.5, 0.4, 0.5, 0.5), lambda text: 1.0)
    plain = plan_case_episode(spec, book, timings, screens, settings, voice)
    promoted = plan_case_episode(spec, book, timings, screens, settings, voice, promote=True)
    assert [cue.text for cue in promoted.cues] == [cue.text for cue in plain.cues]
    assert promoted.cues[-1].end_s < promoted.duration_s - settings.art.end_screen_s + 1


def test_book_facts_on_the_extra_screens_come_from_the_pack(episode_parts, settings):
    book, spec, timings, screens = episode_parts
    promoted = plan_case_episode(spec, book, timings, screens, settings, promote=True)
    screens_by_kind = {
        s.round_plan.kind: s.round_plan for s in promoted.segments if s.kind == "case_screen"
    }
    for kind in ("book", "end"):
        plan = screens_by_kind[kind]
        assert plan.lead == book.title
        assert plan.text == f"{len(book.puzzles)} puzzles · {len(book.story.mysteries)} mysteries"


def test_every_segment_draws_the_scene_of_its_mystery(episode_parts, settings):
    book, spec, timings, screens = episode_parts
    plan = plan_case_episode(spec, book, timings, screens, settings, promote=True)
    assert {segment.art_index for segment in plan.segments} == {spec.mystery - 1}


def test_a_quiz_act_draws_its_own_scene(settings, book):
    from test_render_pipeline import _three_act_spec

    spec = _three_act_spec(book)
    plan = plan_episode(spec, book, settings)
    bumpers = [segment for segment in plan.segments if segment.kind == "bumper"]
    assert [segment.art_index for segment in bumpers] == list(range(len(bumpers)))
    for index, segment in enumerate(plan.segments):
        if segment.kind != "bumper":
            earlier = [s for s in plan.segments[:index] if s.kind == "bumper"]
            assert segment.art_index == len(earlier) - 1


# ----- frames: safe zone, determinism, motion -----


def _case_plan(book, settings, solve_s=20.0):
    timings = load_case_profile(PROFILE)
    return plan_case_round(book, 1, None, timings, solve_s=solve_s)


def _round(book, built, settings, theme, fonts, with_art=True):
    plan = _case_plan(book, settings)
    painter = ArtPainter(built.art, settings, 0) if with_art else None
    layout = build_layout(settings, with_art)
    return plan, CaseRoundComposer(plan, BADGE, settings, theme, fonts, layout, painter)


def _inside(box: Rect, outer: Rect) -> bool:
    eps = 1e-6
    return (
        box.x >= outer.x - eps
        and box.y >= outer.y - eps
        and box.right <= outer.right + eps
        and box.bottom <= outer.bottom + eps
    )


def test_every_pasted_picture_of_a_round_stays_in_its_box(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    plan, composer = _round(book, built, settings, theme, fonts)
    safe = settings.safe_zone.area(settings.stage)
    keep_clear = settings.safe_zone.keep_clear(settings.stage)
    names = set()
    for i in range(0, int(plan.duration_s * 2), 3):  # every 1.5 s, past the end of the solve
        composer.frame(i / 2)
        for drawn in composer.art.drawn:
            names.add(drawn.name)
            assert _inside(drawn.box, drawn.allowed), (i, drawn)
            assert _inside(drawn.allowed, safe)
            assert not any(drawn.box.intersects(zone) for zone in keep_clear)
    assert names == {"vignette", "badge_cover"}


def test_the_vignette_leaves_before_the_clue_and_the_badge_cover_stays(
    art_book, built, settings, theme, fonts
):
    _, _, book = art_book
    plan, composer = _round(book, built, settings, theme, fonts)
    composer.frame(plan.clue_start_s - settings.art.fade_s / 2)  # half faded, still drawn
    assert "vignette" in [d.name for d in composer.art.drawn]
    composer.frame(plan.clue_start_s)  # the fade has run out
    assert [d.name for d in composer.art.drawn] == ["badge_cover"]
    composer.frame(plan.clue_start_s + 2.0)
    assert [d.name for d in composer.art.drawn] == ["badge_cover"]
    composer.frame(5.0)
    assert [d.name for d in composer.art.drawn] == ["vignette", "badge_cover"]


def test_the_vignette_fades_in_at_the_start(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    _, composer = _round(book, built, settings, theme, fonts)
    composer.frame(0.0)
    assert [d.name for d in composer.art.drawn] == ["badge_cover"]  # opacity 0 draws nothing
    composer.frame(settings.art.fade_s / 2)
    assert "vignette" in [d.name for d in composer.art.drawn]


def test_a_round_frame_is_a_pure_function_of_time(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    _, first = _round(book, built, settings, theme, fonts)
    _, second = _round(book, built, settings, theme, fonts)
    for t in (0.0, 3.3, 11.0, 19.9, 30.0):
        assert first.frame(t).tobytes() == second.frame(t).tobytes()
    # The same composer, asked again after other times, still gives the same pixels.
    again = first.frame(3.3).tobytes()
    first.frame(25.0)
    assert first.frame(3.3).tobytes() == again


def test_the_art_in_a_round_moves_from_frame_to_frame(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    # The shipped config sets vignette_zoom_end = 1.0 (no slow push), so pin a push here.
    # This test checks that the painter animates the window, not the shipped tuning.
    pushing = replace(settings, art=replace(settings.art, vignette_zoom_end=1.25))
    _, composer = _round(book, built, pushing, theme, fonts)
    vignette = build_layout(pushing, True).vignette
    crop = (int(vignette.x), int(vignette.y), int(vignette.right), int(vignette.bottom))
    seconds = [5.0 + step / 30 for step in range(0, 90, 3)]  # every 0.1 s for 3 s
    crops = [composer.frame(t).crop(crop).tobytes() for t in seconds]
    assert len(set(crops)) == len(crops)
    badge = build_layout(settings, True).badge
    box = (int(badge.x), int(badge.y), int(badge.x + 70), int(badge.bottom))
    thumbs = {composer.frame(1.0 + i / 30).crop(box).tobytes() for i in range(0, 30, 3)}
    assert len(thumbs) > 1  # the cover bobs


def test_a_round_without_art_draws_the_same_frame_with_or_without_the_painter_off(
    art_book, built, settings, theme, fonts
):
    _, _, book = art_book
    _, plain = _round(book, built, settings, theme, fonts, with_art=False)
    assert plain.art is None
    frame = plain.frame(5.0)
    assert frame.tobytes() == plain.frame(5.0).tobytes()
    _, with_art = _round(book, built, settings, theme, fonts)
    # Outside the vignette and the badge the two frames are the same picture.
    layout = build_layout(settings, True)
    difference = ImageChops.difference(frame, with_art.frame(5.0)).getbbox()
    assert difference is not None
    left, top, right, bottom = difference
    assert _inside(
        Rect(left, top, right - left, bottom - top), Rect(layout.badge.x, 212, 1920, 1080)
    )


def _screen(kind, book, settings, theme, fonts, art, duration=30.0):
    plan = CaseScreenPlan(
        kind, "The case", "Port", duration, lead="Dummy hook.", text="Dummy text for the screen."
    )
    layout = build_screen_layout(settings, bool(art and art.cover))
    painter = ArtPainter(art, settings, 0) if art else None
    return plan, ScreenComposer(plan, BADGE, settings, theme, fonts, layout, painter)


def test_the_hook_art_moves_and_is_deterministic(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    _, first = _screen("opening", book, settings, theme, fonts, built.art)
    _, second = _screen("opening", book, settings, theme, fonts, built.art)
    frames = [first.frame(t) for t in (2.0, 2.0 + 1 / 30, 15.0)]
    assert frames[0].tobytes() != frames[1].tobytes()  # a push-in changes every frame
    assert frames[0].tobytes() != frames[2].tobytes()
    assert second.frame(15.0).tobytes() == frames[2].tobytes()


def test_the_hook_text_still_stands_on_a_darkened_picture(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    _, with_art = _screen("opening", book, settings, theme, fonts, built.art)
    frame = with_art.frame(1.0)
    # The scene's light grey sky (224) is darkened by the scrim, so no pixel stays that light
    # except text, which lies inside the safe area.
    body = frame.crop((900, 600, 1800, 700)).convert("L")
    assert body.getextrema()[1] < 200


@pytest.mark.parametrize("kind", ["book", "end"])
def test_the_cover_screens_keep_the_tilted_cover_in_its_box(
    kind, art_book, built, settings, theme, fonts
):
    _, _, book = art_book
    _, composer = _screen(kind, book, settings, theme, fonts, built.art)
    layout = composer.layout
    safe = settings.safe_zone.area(settings.stage)
    seen = set()
    for i in range(0, 8 * 30, 7):  # a whole tilt period
        composer.frame(i / 30)
        cover = next(d for d in composer.art.drawn if d.name == "cover")
        assert _inside(cover.box, layout.cover) and _inside(layout.cover, safe)
        seen.add(round(cover.box.w))
    assert len(seen) > 1  # the tilt changes the turned picture's size


def test_a_cover_screen_without_a_cover_is_a_plan_error(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    no_cover = ArtSet(built.art.scenes, None)
    with pytest.raises(PlanError, match="cleared cover"):
        _screen("book", book, settings, theme, fonts, no_cover)
    with pytest.raises(PlanError, match="cleared cover"):
        _screen("end", book, settings, theme, fonts, None)


def test_the_end_screen_slots_pulse_and_stay_clear_of_the_corner(
    art_book, built, settings, theme, fonts
):
    _, _, book = art_book
    _, composer = _screen("end", book, settings, theme, fonts, built.art)
    layout = composer.layout
    corner = settings.safe_zone.keep_clear(settings.stage)[0]
    assert len(layout.slots) == 2
    for slot in layout.slots:
        assert not slot.intersects(corner)
        assert slot.w == settings.art.slot_w and slot.h == settings.art.slot_h
    edge = layout.slots[0]
    top_edge = (int(edge.x + 100), int(edge.y) - 1, int(edge.x + 140), int(edge.y) + 6)
    colours = {composer.frame(t / 2).crop(top_edge).tobytes() for t in range(0, 17)}
    assert len(colours) > 1


def test_the_badge_text_moves_right_for_a_cover(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    _, with_cover = _screen("opening", book, settings, theme, fonts, built.art)
    _, without = _screen("opening", book, settings, theme, fonts, None)
    first = lambda composer: min(  # noqa: E731
        item.box.x for item in composer.drawn_text if item.name == "badge"
    )
    assert first(with_cover) > first(without) + 40
    badge = with_cover.layout.badge
    for item in with_cover.drawn_text:
        if item.name == "badge":
            assert _inside(item.box, badge)


def test_the_bumper_strip_slides_in_then_drifts_inside_its_box(
    art_book, built, settings, theme, fonts
):
    _, _, book = art_book
    painter = ArtPainter(built.art, settings, 0)
    bumper = BumperComposer("Act 1", "A line.", 90, settings, theme, fonts, painter)
    strip = bumper_strip_box(settings)
    crop = (int(strip.x), int(strip.y), int(strip.right), int(strip.bottom))
    start = bumper.frame(0).crop(crop).tobytes()
    sliding = bumper.frame(15).crop(crop).tobytes()
    settled = bumper.frame(60).crop(crop).tobytes()
    drifting = bumper.frame(75).crop(crop).tobytes()
    assert len({start, sliding, settled, drifting}) == 4
    for index in (0, 15, 60, 89):
        bumper.frame(index)
        assert all(_inside(d.box, strip) for d in painter.drawn)
    again = BumperComposer("Act 1", "A line.", 90, settings, theme, fonts,
                           ArtPainter(built.art, settings, 0))  # fmt: skip
    assert again.frame(60).tobytes() == bumper.frame(60).tobytes()


def test_a_bumper_without_art_is_unchanged(art_book, built, settings, theme, fonts):
    plain = BumperComposer("Act 1", "A line.", 90, settings, theme, fonts)
    same = BumperComposer("Act 1", "A line.", 90, settings, theme, fonts, None)
    assert plain.frame(40).tobytes() == same.frame(40).tobytes()


def test_a_quiz_round_takes_the_vignette_and_never_hides_it(
    art_book, built, settings, theme, fonts, book
):
    from kdp_longform.application.still_round import plan_still_round

    plan = plan_still_round(book, 1, None, "normal", 5, settings)
    composer = RoundComposer(
        plan, BADGE, settings, theme, fonts, build_layout(settings, True),
        ArtPainter(built.art, settings, 0),
    )  # fmt: skip
    for t in (0.0, 5.0, plan.duration_s - 1):
        composer.frame(t)
    assert "vignette" in [d.name for d in composer.art.drawn]


def test_a_painter_with_no_scene_draws_no_vignette(art_book, built, settings, theme, fonts):
    _, _, book = art_book
    cover_only = ArtSet((), built.art.cover)
    plan = _case_plan(book, settings)
    composer = CaseRoundComposer(
        plan, BADGE, settings, theme, fonts, build_layout(settings, False),
        ArtPainter(cover_only, settings, 0),
    )  # fmt: skip
    composer.frame(5.0)
    assert [d.name for d in composer.art.drawn] == ["badge_cover"]


def test_art_image_data_can_cross_a_process_boundary():
    import pickle

    art = ArtSet((ArtImage("a.png", 10, 8, "x.svg"),), ArtImage("c.png", 5, 7, "c.pdf"))
    assert pickle.loads(pickle.dumps(art)) == art
    assert Raster is not None
    assert PACK.is_file()


def test_plan_counts_the_mention_and_end_screen_only_when_the_art_is_on(art_book, capsys):
    import re
    import shutil

    from kdp_longform.main import main

    tmp_path, _folder, _book = art_book
    shutil.copytree(ROOT / "config", tmp_path / "config")
    command = ["--root", str(tmp_path), "plan", "--book", "synthetic-case", "--mystery", "1"]

    def minutes(extra):
        assert main([*command, *extra]) == 0
        return float(re.search(r"([\d.]+) min, \d+ chapters", capsys.readouterr().out).group(1))

    with_art = minutes([])
    without = minutes(["--no-art"])
    assert with_art > without  # the cover is cleared, so the mention and the end screen count
