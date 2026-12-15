"""ART-C: the art pulses on found words, the closing screen pulls out, and item cards sit on the
case board (ADR 0010). Everything draws from synthetic art and invented names."""

from dataclasses import replace

import pytest
from art_data import ROOT, make_art_book
from PIL import ImageChops

from kdp_longform.application.case_round import plan_case_round
from kdp_longform.domain.art_motion import pulse_amount
from kdp_longform.domain.case_board import BoardClue, board_clues
from kdp_longform.domain.case_screen import CaseScreenPlan, screen_state_at
from kdp_longform.domain.errors import PlanError
from kdp_longform.domain.item_card import card_sharpness, not_carried_by
from kdp_longform.domain.layout import build_layout, build_screen_layout
from kdp_longform.domain.settings import Rect
from kdp_longform.domain.story import ClueFact, Mystery, Solution
from kdp_longform.infrastructure.art_library import build_art
from kdp_longform.infrastructure.art_painter import ArtPainter
from kdp_longform.infrastructure.case_composer import CaseRoundComposer
from kdp_longform.infrastructure.config import load_case_profile
from kdp_longform.infrastructure.fonts import FontRegistry
from kdp_longform.infrastructure.pymupdf_rasteriser import PyMuPdfRasteriser
from kdp_longform.infrastructure.screen_composer import ScreenComposer

BADGE = "From: Synthetic Case Book on Amazon"
PROFILE = ROOT / "config" / "profiles" / "case_file.toml"


# ----- rules (thorough: a mistake here is silent) -----


def test_a_not_carried_fact_adds_a_note_and_only_the_not_facts_cross_out():
    clues = board_clues(
        [
            ClueFact("not_carried", ("Baker", "Rope")),
            ClueFact("not_weapon", ("Dagger",)),
            ClueFact("carried", ("Cook", "Candle")),
        ],
        ["a", "b", "c"],
    )
    assert clues[0] == BoardClue("a", None, ("Rope", "Baker"))
    assert clues[1] == BoardClue("b", ("item", "Dagger"), None)
    assert clues[2] == BoardClue("c", None, None)


def test_a_card_is_locked_until_its_puzzle_and_sharpens_on_that_boards_start():
    sharpen = 1.2
    # The item is the missing word of puzzle 3 (index 2).
    assert (
        card_sharpness(2, shown=2, first_new_clue=1, highlight_new=True, t=5, sharpen_s=sharpen)
        == 0
    )
    assert card_sharpness(2, 3, 2, True, 0.0, sharpen) == 0.0
    assert card_sharpness(2, 3, 2, True, 0.6, sharpen) == pytest.approx(0.5)
    assert card_sharpness(2, 3, 2, True, 9.0, sharpen) == 1.0
    # Later boards and the final board show it sharp at once.
    assert card_sharpness(2, 4, 3, True, 0.0, sharpen) == 1.0
    assert card_sharpness(2, 10, 0, False, 0.0, sharpen) == 1.0
    # The first board has no clue yet, so every item with a puzzle is locked.
    assert card_sharpness(0, 0, 0, False, 9.0, sharpen) == 0.0
    assert card_sharpness(None, 0, 0, False, 0.0, sharpen) == 1.0


def test_a_note_lists_the_suspects_of_the_clues_that_have_appeared():
    clues = (
        BoardClue("1", None, ("Rope", "Baker")),
        BoardClue("2", None, ("Dagger", "Cook")),
        BoardClue("3", None, ("Rope", "Cook")),
        BoardClue("4", None, ("Rope", "Baker")),  # the same suspect twice shows once
    )
    assert not_carried_by(clues, 0, (1.0, 1.0, 1.0, 1.0), "Rope") == ("Baker", "Cook")
    assert not_carried_by(clues, 0, (1.0, 1.0, 1.0, 1.0), "Candle") == ()
    # From clue 2 on the clues are new: clue 3 has not appeared yet, clue 4 has not either.
    assert not_carried_by(clues, 1, (1.0, 0.0, 0.0), "Rope") == ("Baker",)


def _mystery(missing_words, items=("Rope", "Pulley Rope", "Gong  Mallet")):
    return Mystery(
        1, "t", "port", ("A",), ("B",), items, Solution("A", "B", items[0]), (), missing_words, ()
    )


def test_an_item_unlocks_with_the_puzzle_whose_missing_word_it_is():
    mystery = _mystery(("BAKER", "PULLEY ROPE", "GONG MALLET", "PULLEY ROPE"))
    assert mystery.unlock_clue("Pulley Rope") == 1  # case and spacing do not matter, first wins
    assert mystery.unlock_clue("Gong Mallet") == 2
    assert mystery.unlock_clue("Rope") is None  # whole names only


def test_pulses_do_not_stack_and_end_with_their_time():
    starts = (2.0, 4.0)
    assert pulse_amount(1.9, starts, 0.7) == 0.0
    assert pulse_amount(2.0, starts, 0.7) == 0.0
    assert pulse_amount(2.35, starts, 0.7) == pytest.approx(1.0)
    assert pulse_amount(2.7, starts, 0.7) == 0.0
    assert pulse_amount(3.0, starts, 0.7) == 0.0
    assert pulse_amount(4.35, starts, 0.7) == pytest.approx(1.0)
    assert pulse_amount(2.35, (2.0, 2.1), 0.7) <= 1.0


def test_a_round_pulses_once_for_each_found_word_and_not_for_the_missing_word(book):
    plan = plan_case_round(book, 1, None, load_case_profile(PROFILE), solve_s=20.0)
    times = plan.found_times_s
    assert len(times) == len(plan.targets) == len(plan.words) - 1
    assert times[0] == plan.reveal_start_s
    assert all(
        later - earlier == pytest.approx(plan.reveal_per_word_s)
        for earlier, later in zip(times, times[1:], strict=False)
    )
    assert all(plan.missing_start_s > start for start in times)


# ----- frames -----


@pytest.fixture
def art_book(tmp_path):
    return make_art_book(tmp_path)


@pytest.fixture
def art(art_book, settings, tmp_path):
    folder, book = art_book
    build = build_art(book, folder, settings, PyMuPdfRasteriser(tmp_path / "cache" / "raster"))
    return build.art


@pytest.fixture
def fonts(font_folder):
    return FontRegistry(font_folder)


def _inside(box: Rect, outer: Rect) -> bool:
    eps = 1e-6
    return (
        box.x >= outer.x - eps
        and box.y >= outer.y - eps
        and box.right <= outer.right + eps
        and box.bottom <= outer.bottom + eps
    )


class QuietRound(CaseRoundComposer):
    """The same round with no pulses, to see what a pulse changes."""

    def found_times_s(self):
        return ()


def _round(book, art, settings, theme, fonts, pulses=True):
    plan = plan_case_round(book, 1, None, load_case_profile(PROFILE), solve_s=20.0)
    kind = CaseRoundComposer if pulses else QuietRound
    composer = kind(
        plan,
        BADGE,
        settings,
        theme,
        fonts,
        build_layout(settings, True),
        ArtPainter(art, settings, 0),
    )
    return plan, composer


def test_the_art_window_pulses_at_a_found_word_and_only_there(
    art_book, art, settings, theme, fonts
):
    _, book = art_book
    plan, pulsing = _round(book, art, settings, theme, fonts)
    _, quiet = _round(book, art, settings, theme, fonts, pulses=False)
    window = build_layout(settings, True).vignette
    pulse_s = settings.art.pulse_s
    assert plan.reveal_per_word_s > pulse_s + 0.1  # the check below needs a gap between pulses
    peak = plan.found_times_s[0] + pulse_s / 2
    changed = ImageChops.difference(pulsing.frame(peak), quiet.frame(peak)).getbbox()
    assert changed is not None
    assert _inside(
        Rect(changed[0], changed[1], changed[2] - changed[0], changed[3] - changed[1]), window
    )
    after = plan.found_times_s[0] + pulse_s + 0.05  # between two pulses
    assert ImageChops.difference(pulsing.frame(after), quiet.frame(after)).getbbox() is None
    assert ImageChops.difference(pulsing.frame(1.0), quiet.frame(1.0)).getbbox() is None


def _screen(kind, settings, theme, fonts, art, **fields):
    plan = CaseScreenPlan(kind, "Case", "Port", fields.pop("duration_s", 12.0), **fields)
    layout = build_screen_layout(settings, bool(art and art.cover))
    painter = ArtPainter(art, settings, 0) if art else None
    return plan, ScreenComposer(plan, BADGE, settings, theme, fonts, layout, painter)


def test_the_closing_screen_pulls_the_scene_out_and_keeps_its_text_in_the_safe_zone(
    art, settings, theme, fonts
):
    plan, composer = _screen("outro", settings, theme, fonts, art, lead="The case is closed.")
    painter = composer.art
    size = (settings.stage.width, settings.stage.height)
    close = painter.scene_view(size, settings.art.outro_zoom_start, settings.art.hook_focus)
    whole = painter.scene_view(size, 1.0, settings.art.hook_focus)
    assert painter.hook_frame(0.0, plan.duration_s, pull_out=True).tobytes() == close.tobytes()
    assert (
        painter.hook_frame(plan.duration_s, plan.duration_s, pull_out=True).tobytes()
        == whole.tobytes()
    )
    assert composer.frame(0.0).tobytes() != composer.frame(plan.duration_s - 0.1).tobytes()
    for t in (0.0, 6.0, plan.duration_s - 0.1):
        composer.frame(t)
    assert composer.drawn_text
    assert all(_inside(item.box, item.allowed) for item in composer.drawn_text)
    # Without art the closing screen keeps its plain background.
    _, plain = _screen("outro", settings, theme, fonts, None, lead="The case is closed.")
    assert plain.frame(0.0).tobytes() != composer.frame(0.0).tobytes()


NAMES = (("Baker", "Cook"), ("Cellar", "Attic"), ("Rope", "Dagger", "Candle"))
TAGS = ("rope", "blade", "candle")


def _board(
    art,
    settings,
    theme,
    fonts,
    clues,
    *,
    unlocks=(None, None, None),
    first_new=0,
    highlight=False,
    art_on=True,
):
    return _screen(
        "board",
        settings,
        theme,
        fonts,
        art if art_on else None,
        duration_s=12.0,
        build_s=6.0,
        appear_s=0.6,
        names=NAMES,
        clues=tuple(clues),
        first_new_clue=first_new,
        highlight_new=highlight,
        board_rows=4,
        item_tags=TAGS,
        item_unlocks=unlocks,
    )


CLUES = (
    BoardClue("1. The Rope is not the weapon.", ("item", "Rope")),
    BoardClue("2. The Cook did not carry the Dagger.", None, ("Dagger", "Cook")),
    BoardClue("3. The Baker carried the Candle.", None),
)


def test_only_a_not_weapon_clue_strikes_a_card_and_a_not_carried_clue_adds_a_note(
    art, settings, theme, fonts
):
    plan, composer = _board(art, settings, theme, fonts, CLUES)
    state = screen_state_at(plan, 11.0)
    assert composer.crossed_names(state) == {("item", "Rope"): 1.0}
    composer.frame(11.0)
    kinds = [item.name for item in composer.drawn_text]
    assert kinds.count("note") == 1  # the Dagger only
    _, early = _board(art, settings, theme, fonts, CLUES)
    early.frame(0.2)  # clue 2 has not appeared yet
    assert "note" not in [item.name for item in early.drawn_text]


def test_a_locked_card_hides_its_name_and_sharpens_in_its_board(art, settings, theme, fonts):
    sharpen = settings.art.card_sharpen_s
    clues = (*CLUES, BoardClue("4. The Cook is innocent.", None))
    # The Dagger is the missing word of puzzle 4: the board after puzzle 4 sharpens its card.
    _, locked = _board(
        art, settings, theme, fonts, CLUES, unlocks=(None, 3, None), first_new=2, highlight=True
    )
    assert locked.card_sharpness_at(0.0) == (1.0, 0.0, 1.0)
    _, sharpening = _board(
        art, settings, theme, fonts, clues, unlocks=(None, 3, None), first_new=3, highlight=True
    )
    assert sharpening.card_sharpness_at(0.0)[1] == 0.0
    assert 0.0 < sharpening.card_sharpness_at(sharpen / 2)[1] < 1.0
    assert sharpening.card_sharpness_at(sharpen + 0.1) == (1.0, 1.0, 1.0)
    # The locked card is a pixelated icon: it has far fewer different pixels than the sharp one.
    locked_frame = locked.frame(0.0)
    box = [item.box for item in locked.art.drawn if item.name == "item_icon"][1]  # the Dagger
    area = (round(box.x), round(box.y), round(box.right), round(box.bottom))
    crop = locked_frame.crop(area)
    sharp_crop = sharpening.frame(5.0).crop(area)
    # Blocks of one flat grey each, against the many smoothed greys of a sharp icon.
    assert len(crop.getcolors(10**6)) <= 6 < len(sharp_crop.getcolors(10**6))


def test_every_card_part_stays_in_the_board_body_and_the_frame_changes(art, settings, theme, fonts):
    plan, composer = _board(
        art, settings, theme, fonts, CLUES, unlocks=(None, 2, None), first_new=2, highlight=True
    )
    frames = {composer.frame(t / 30).tobytes() for t in range(0, 40)}
    assert len(frames) > 20  # the bar moves on every frame, and the card sharpens
    body = composer.layout.body
    icons = [item for item in composer.art.drawn if item.name == "item_icon"]
    assert len(icons) == 3
    assert all(_inside(item.box, body) for item in icons)
    assert all(_inside(item.box, item.allowed) for item in composer.drawn_text)


def test_a_board_without_art_keeps_its_plain_name_list(art, settings, theme, fonts):
    plan, plain = _board(art, settings, theme, fonts, CLUES, art_on=False)
    untagged = replace(plan, item_tags=(), item_unlocks=())
    layout = build_screen_layout(settings, False)
    again = ScreenComposer(untagged, BADGE, settings, theme, fonts, layout, None)
    for t in (0.5, 5.0, 11.0):
        assert plain.frame(t).tobytes() == again.frame(t).tobytes()


def test_a_card_that_cannot_hold_its_text_fails_before_any_frame(art, settings, theme, fonts):
    wrong = replace(_board(art, settings, theme, fonts, CLUES)[0], item_tags=("rope",))
    layout = build_screen_layout(settings, True)
    with pytest.raises(PlanError, match="differ in number"):
        ScreenComposer(wrong, BADGE, settings, theme, fonts, layout, ArtPainter(art, settings, 0))
    many = tuple(
        BoardClue(f"{i}. x.", None, ("Dagger", f"Suspect with a very long name number {i}"))
        for i in range(6)
    )
    with pytest.raises(PlanError, match="card note does not fit"):
        _board(art, settings, theme, fonts, many)
