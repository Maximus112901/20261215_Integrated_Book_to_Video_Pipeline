import pytest

from kdp_longform.application.still_round import plan_still_round
from kdp_longform.domain.book import attribution_badge
from kdp_longform.domain.layout import build_layout
from kdp_longform.infrastructure.fonts import FontLicenceError, FontRegistry
from kdp_longform.infrastructure.pillow_composer import RoundComposer

ENTRY = """[[font]]
id = "f"
file = "f.ttf"
licence = "OFL-1.1"
licence_file = "OFL.txt"
commercial_use = {commercial}
source = "x"
accessed = "2026-12-02"
"""


def _write_fonts_toml(folder, body):
    (folder / "fonts.toml").write_text(body, encoding="utf-8")


def test_font_without_entry_is_refused(tmp_path):
    _write_fonts_toml(tmp_path, "")
    with pytest.raises(FontLicenceError, match="no entry"):
        FontRegistry(tmp_path).path("f")


def test_font_with_missing_files_or_no_commercial_use_is_refused(tmp_path):
    _write_fonts_toml(tmp_path, ENTRY.format(commercial="true"))
    with pytest.raises(FontLicenceError, match="missing"):
        FontRegistry(tmp_path).path("f")
    _write_fonts_toml(tmp_path, ENTRY.format(commercial="false"))
    with pytest.raises(FontLicenceError, match="commercial"):
        FontRegistry(tmp_path)


def test_incomplete_entry_is_refused(tmp_path):
    _write_fonts_toml(tmp_path, '[[font]]\nid = "f"\n')
    with pytest.raises(FontLicenceError, match="lacks"):
        FontRegistry(tmp_path)


def _composer(book, settings, theme, font_folder, count):
    plan = plan_still_round(book, 1, None, "normal", count, settings)
    composer = RoundComposer(
        plan,
        attribution_badge(book),
        settings,
        theme,
        FontRegistry(font_folder),
        build_layout(settings),
    )
    return plan, composer


def test_frame_is_stage_sized_and_all_text_is_inside_the_safe_zone(
    book, settings, theme, font_folder
):
    plan, composer = _composer(book, settings, theme, font_folder, 5)
    safe = settings.safe_zone.area(settings.stage)
    keep_clear = settings.safe_zone.keep_clear(settings.stage)
    for t in (0, plan.establish_s + 5, plan.reveal_start_s + 4, plan.duration_s - 0.1):
        frame = composer.frame(t)
        assert frame.size == (settings.stage.width, settings.stage.height)
    names = {drawn.name for drawn in composer.drawn_text}
    assert {"badge", "header", "timer", "score", "word_bank"} <= names
    bar = composer.layout.timer_bar
    for drawn in composer.drawn_text:
        if drawn.name == "timer":
            assert drawn.box.bottom <= bar.y - 12, "the digits must stay clear of the bar"
        assert drawn.box.inside(safe), drawn.name
        assert not any(drawn.box.intersects(zone) for zone in keep_clear), drawn.name


def test_frames_are_identical_when_drawn_twice(book, settings, theme, font_folder):
    plan, first = _composer(book, settings, theme, font_folder, 3)
    _, second = _composer(book, settings, theme, font_folder, 3)
    t = plan.reveal_start_s + 3
    assert first.frame(t).tobytes() == second.frame(t).tobytes()
