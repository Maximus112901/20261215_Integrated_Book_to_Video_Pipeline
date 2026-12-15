import pytest
from pypdf import PdfReader
from reportlab.lib.utils import simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.cover_pdf import (
    BLURB_PT,
    PALETTES,
    TEMPLATES,
    back_blurb,
    back_text_area,
    blurb_lines,
    fit_title,
    fit_title_stacked,
    render_cover,
    safe_area,
    spine_font_size,
    subtitle_lines,
)
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.core.pdf import register_fonts
from puzzlebook.puzzles.base import BODY_FONT, BOLD_FONT, Rect
from tests.demo_words import word_lists

PAGES = 100  # the spine is wide enough for spine text at KDP's minimum font size


def _book(title="Winter Camping Word Search") -> BookSpec:
    return BookSpec(
        title=title,
        author="Test Author",
        seed=5,
        page_count=PAGES,
        params={"size": 15, "difficulty": "medium"},
        puzzles=[
            PuzzleContent(subtheme=f"Set {number}", words=words)
            for number, words in enumerate(word_lists(3), start=1)
        ],
    )


def test_safe_area_shrinks_every_side():
    assert safe_area(Rect(10, 20, 100, 200), 5) == Rect(15, 25, 90, 190)


def test_back_text_stays_above_the_barcode_half():
    back = Rect(9, 9, 432, 648)
    area = back_text_area(back, 9, 18)
    assert area.y >= back.y + back.height / 2 + 18
    assert area.y + area.height == pytest.approx(back.y + back.height - 9)


def test_long_title_wraps_and_stays_at_least_the_minimum_size():
    register_fonts(load_config())
    lines, size = fit_title("A Very Long Title " * 8, 300, 200)
    assert size >= 24
    assert len(lines) <= 4 or size == 24
    short_lines, short_size = fit_title("Camping", 300, 200)
    assert short_lines == ["Camping"] and short_size == 54


def _stack_extent(stack, font, width):
    """Each line's printed width at its own size and tracking, and the stack's height."""
    widths = [
        line.pt * (stringWidth(line.text, font, 1) + len(line.text) * line.tracking_em)
        for line in stack.lines
    ]
    assert all(line_width <= width + 0.01 for line_width in widths)
    return widths, sum(line.pt for line in stack.lines) * stack.line_height


def test_a_stacked_title_fits_its_box_and_keeps_its_sizes_even():
    register_fonts(load_config())
    width, height = 400, 300
    for title in ("DETECTIVE WORD KIT", "COZY MURDER MYSTERY WORD SEARCH", "PUZZLES"):
        stack = fit_title_stacked(title, width, height)
        _, stack_height = _stack_extent(stack, BOLD_FONT, width)
        assert stack_height <= height + 0.01
        sizes = [line.pt for line in stack.lines]
        assert max(sizes) <= min(sizes) * 1.6 + 0.01
        assert len(stack.lines) <= 4
        assert " ".join(line.text for line in stack.lines) == title


def test_a_stacked_title_fills_more_of_the_width_than_one_size_for_every_line():
    register_fonts(load_config())
    width, height = 400, 300
    title = "DETECTIVE WORD KIT"
    stack = fit_title_stacked(title, width, height, line_height=1.0)
    stacked_widths, _ = _stack_extent(stack, BOLD_FONT, width)
    lines, size = fit_title(title, width, height, line_height=1.0)
    plain_widths = [stringWidth(line, BOLD_FONT, size) for line in lines]
    assert sum(stacked_widths) / len(stacked_widths) > sum(plain_widths) / len(plain_widths)
    # The shortest line is no longer left with empty space beside it.
    assert min(stacked_widths) > 0.85 * width


def test_a_one_word_stacked_title_is_one_line_limited_by_the_box():
    register_fonts(load_config())
    stack = fit_title_stacked("PUZZLES", 600, 40, max_pt=150)
    assert len(stack.lines) == 1
    assert stack.lines[0].pt <= 40 + 0.01  # the height, not the width, is the limit here


def test_a_title_that_fits_no_split_falls_back_to_one_size_for_every_line():
    register_fonts(load_config())
    stack = fit_title_stacked("A Very Long Title " * 8, 300, 200)
    sizes = {line.pt for line in stack.lines}
    assert len(sizes) == 1 and sizes.pop() >= 24
    assert len(stack.lines) <= 4 or stack.lines[0].pt == 24


def test_a_stacked_title_is_the_same_every_time():
    register_fonts(load_config())
    first = fit_title_stacked("Detective Word Kit 2026", 400, 300)
    assert first == fit_title_stacked("Detective Word Kit 2026", 400, 300)


def test_spine_text_is_skipped_when_it_would_be_below_the_font_minimum():
    assert spine_font_size(14.6, 600, 4.5, 6.0, 7) is None  # 90 pages of white paper
    assert spine_font_size(16.2, 600, 4.5, 6.0, 7) == pytest.approx(7.2)  # 100 pages
    assert spine_font_size(16.2, 30, 4.5, 6.0, 7) is None  # title too long for the spine


def test_blurb_uses_only_the_counts_it_is_given():
    text = back_blurb(20, 15, 90)
    assert "20 word search puzzles" in text and "15 x 15" in text and "90 pages" in text
    assert "grids" not in back_blurb(20, None, 90)
    assert "mystery" not in back_blurb(20, 15, 90).lower()


def test_story_blurb_adds_the_mystery_count_and_keeps_the_other_counts():
    text = back_blurb(60, 13, 98, mysteries=6)
    assert text.startswith("6 mysteries in 60 word search puzzles with 13 x 13 grids.")
    assert "98 pages" in text and "final puzzle" in text


def test_blurb_never_ends_on_a_lone_word_and_keeps_every_word():
    register_fonts(load_config())
    text = back_blurb(60, 13, 98, mysteries=6)
    raw_orphans = 0
    for width in range(150, 400):
        raw = simpleSplit(text, BODY_FONT, BLURB_PT, width)
        raw_orphans += len(raw) > 1 and " " not in raw[-1]
        lines = blurb_lines(text, BODY_FONT, BLURB_PT, width)
        assert " ".join(lines).split() == text.split()
        assert all(stringWidth(line, BODY_FONT, BLURB_PT) <= width for line in lines)
        assert len(lines) == 1 or " " in lines[-1], f"width {width}: {lines[-1]!r}"
    assert raw_orphans, "the scan never produced an orphan, so it proves nothing"


def test_blurb_wrap_is_unchanged_when_there_is_no_orphan():
    register_fonts(load_config())
    assert blurb_lines("short", BODY_FONT, BLURB_PT, 400) == ["short"]
    text = "alpha beta gamma delta epsilon zeta"
    raw = simpleSplit(text, BODY_FONT, BLURB_PT, 120)
    if " " in raw[-1]:
        assert blurb_lines(text, BODY_FONT, BLURB_PT, 120) == raw


@pytest.fixture(scope="module")
def covers(tmp_path_factory):
    folder = tmp_path_factory.mktemp("covers")
    config = load_config()
    paths = {
        name: render_cover(_book(), config, name, "navy", "A Subtitle", folder / f"{name}.pdf")
        for name in TEMPLATES
    }
    paths["again"] = render_cover(_book(), config, "tiles", "navy", "A Subtitle", folder / "b.pdf")
    return paths


@pytest.mark.parametrize("template", TEMPLATES)
def test_cover_is_one_page_of_the_full_wrap_size_with_embedded_fonts(covers, template):
    reader = PdfReader(covers[template])
    geometry = cover_geometry(load_config(), PAGES)
    assert len(reader.pages) == 1
    assert float(reader.pages[0].mediabox.width) == pytest.approx(geometry.width, abs=0.01)
    assert float(reader.pages[0].mediabox.height) == pytest.approx(geometry.height, abs=0.01)
    fonts = reader.pages[0]["/Resources"]["/Font"].values()
    assert fonts
    for font in fonts:
        font = font.get_object()
        descriptor = font.get("/FontDescriptor")
        if descriptor is None:  # composite font: the descriptor sits on the descendant
            descriptor = font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
        assert any(key in descriptor.get_object() for key in ("/FontFile2", "/FontFile3"))
    assert "Test Author" in reader.pages[0].extract_text()


def test_same_inputs_give_the_same_bytes(covers):
    assert covers["tiles"].read_bytes() == covers["again"].read_bytes()


def test_unknown_template_or_palette_is_refused(tmp_path):
    config = load_config()
    with pytest.raises(ValueError, match="template"):
        render_cover(_book(), config, "plain", "navy", None, tmp_path / "x.pdf")
    with pytest.raises(ValueError, match="palette"):
        render_cover(_book(), config, "band", "neon", None, tmp_path / "x.pdf")
    assert "navy" in PALETTES


def test_a_subtitle_that_needs_more_than_three_lines_is_refused_not_cut(tmp_path):
    config = load_config()
    assert len(subtitle_lines("A short subtitle", config, PAGES)) == 1
    long_subtitle = "word " * 40
    with pytest.raises(ValueError, match="lines on the cover"):
        subtitle_lines(long_subtitle, config, PAGES)
    with pytest.raises(ValueError, match="lines on the cover"):
        render_cover(_book(), config, "band", "navy", long_subtitle, tmp_path / "x.pdf")


def test_cli_builds_a_cover_from_saved_lists(tmp_path, capsys):
    db = str(tmp_path / "test.db")
    new_book = ["--db", db, "new-book", "--slug", "camp", "--title", "T", "--author", "A"]
    assert main([*new_book, "--theme", "Camping", "--seed", "1", "--puzzles", "16"]) == 0
    words = ",".join(word_lists(1)[0])
    main(["--db", db, "type-list", "--book", "camp", "--subtheme", "Set", "--words", words])
    args = ["--db", db, "cover", "--book", "camp", "--template", "frame", "--out", str(tmp_path)]
    assert main(args) == 0
    assert len(PdfReader(tmp_path / "cover.pdf").pages) == 1
    assert "No spine text" in capsys.readouterr().out
    assert main([*args[:-2], "--template", "band", "--book", "missing"]) == 1
