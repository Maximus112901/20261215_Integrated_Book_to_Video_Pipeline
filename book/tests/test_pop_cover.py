"""The flat pop cover: its subtitle ribbon, its sunburst, and one real page built by Edge."""

import itertools
import math
import re

import pytest
from pypdf import PdfReader

from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.cover_pdf import PALETTES, _front_region
from puzzlebook.core.models import BookSpec
from puzzlebook.design import DesignError, pop_subtitle, render_html_cover, template_ids
from puzzlebook.design.cover_html import (
    POP_EXTRUDE_STEP_IN,
    POP_EXTRUDE_STEPS,
    POP_RAYS,
    POP_SUBTITLE_MAX_PT,
    _pill_texts,
    _pop_regions,
    _sunburst,
    _upright_fit_box,
)
from puzzlebook.design.design_folder import load_design
from puzzlebook.puzzles.base import BOLD_FONT, Rect
from tests.test_design_folder import _book, _design, needs_edge

DEFAULT_TITLE = "Cozy Murder Mystery Word Search"


def _fit(subtitle: str):
    config = load_config()
    return pop_subtitle(subtitle, config, cover_geometry(config, 8)), config


def test_a_short_pop_subtitle_stays_on_one_line():
    (lines, size), config = _fit("Cozy puzzles")
    assert lines == ["Cozy puzzles"]
    assert config.kdp.fonts.min_pt <= size <= POP_SUBTITLE_MAX_PT


def test_a_pop_subtitle_that_cannot_fit_its_ribbon_is_refused():
    with pytest.raises(ValueError, match="does not fit on its ribbon"):
        _fit(" ".join(["Cozy mystery word search puzzles"] * 8))


def test_the_sunburst_is_flat_solid_wedges():
    burst = _sunburst(400, 700, 200, 350, "#B01F31")
    assert len(burst["paths"]) == POP_RAYS
    assert re.fullmatch(r"#[0-9A-F]{6}", burst["colour"])  # no alpha channel
    assert all(path.startswith("M200.00 350.00L") for path in burst["paths"])


def _pop_title(design, tmp_title=DEFAULT_TITLE, *, subtitle=None):
    from puzzlebook.core.cover_pdf import back_text_area
    from puzzlebook.core.layout import POINTS_PER_INCH
    from puzzlebook.core.pdf import register_fonts
    from puzzlebook.design.cover_html import _pop_layout

    config = load_config()
    register_fonts(config)
    geometry = cover_geometry(config, 100)
    margin = config.kdp.cover.barcode_margin_in * POINTS_PER_INCH
    inset = config.kdp.cover.text_inside_trim_in * POINTS_PER_INCH
    book = _book().model_copy(update={"title": tmp_title})
    return _pop_layout(
        book,
        config,
        geometry,
        PALETTES["crimson"],
        subtitle,
        design,
        "A short blurb.",
        back_text_area(geometry.back, inset, margin),
    )


def test_the_pop_title_lines_each_fit_the_box_in_the_design_font(tmp_path):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    layout = _pop_title(load_design(_design(tmp_path)))
    width_pt = float(layout["title_box"]["width"]) * 72
    sizes = [line["pt"] for line in layout["title_lines"]]
    assert len(set(sizes)) > 1  # stacked: the lines are not all one size
    for line in layout["title_lines"]:
        printed = line["pt"] * (
            stringWidth(line["text"], "Title-bebas-neue", 1)
            + len(line["text"]) * line["tracking_em"]
        )
        assert printed <= width_pt + 0.01


def test_a_design_can_turn_the_stacked_title_off(tmp_path):
    folder = _design(tmp_path)
    # Put first: after the [colours] table the key would belong to that table.
    design_text = (folder / "design.toml").read_text(encoding="utf-8")
    (folder / "design.toml").write_text("stacked_title = false\n" + design_text, encoding="utf-8")
    layout = _pop_title(load_design(folder))
    assert len({line["pt"] for line in layout["title_lines"]}) == 1


def test_a_design_without_the_key_stacks_the_title_by_default(tmp_path):
    assert load_design(_design(tmp_path)).settings.stacked_title is True


def test_pop_is_offered_with_bright_palettes():
    assert "pop" in template_ids()
    assert {"crimson", "violet", "sunshine"} <= set(PALETTES)


def _with_keys(tmp_path, keys: str):
    """A pop design folder with extra top-level keys."""
    folder = _design(tmp_path)
    path = folder / "design.toml"
    design_text = path.read_text(encoding="utf-8").replace('"story"', '"pop"')
    path.write_text(keys + design_text, encoding="utf-8")
    return folder


def _rect(box) -> Rect:
    return Rect(*(float(box[key]) * 72 for key in ("left", "bottom", "width", "height")))


def _inside(inner: Rect, outer: Rect) -> bool:
    slack = 0.01
    return (
        inner.x >= outer.x - slack
        and inner.y >= outer.y - slack
        and inner.x + inner.width <= outer.x + outer.width + slack
        and inner.y + inner.height <= outer.y + outer.height + slack
    )


def _apart(first: Rect, second: Rect) -> bool:
    return (
        first.x + first.width <= second.x
        or second.x + second.width <= first.x
        or first.y + first.height <= second.y
        or second.y + second.height <= first.y
    )


def _tilted_bounds(box: Rect, tilt_deg: float, depth: float) -> Rect:
    """What the title covers: the box plus its shadow (down and right), turned about its centre."""
    centre_x, centre_y = box.x + box.width / 2, box.y + box.height / 2
    angle = math.radians(-tilt_deg)  # CSS turns clockwise; these coordinates have y upwards
    corners = []
    for x in (box.x - centre_x, box.x + box.width + depth - centre_x):
        for y in (box.y - depth - centre_y, box.y + box.height - centre_y):
            corners.append(
                (
                    x * math.cos(angle) - y * math.sin(angle),
                    x * math.sin(angle) + y * math.cos(angle),
                )
            )
    xs, ys = [x for x, _ in corners], [y for _, y in corners]
    return Rect(centre_x + min(xs), centre_y + min(ys), max(xs) - min(xs), max(ys) - min(ys))


@pytest.mark.parametrize("arrangement", ["stack", "card-top"])
@pytest.mark.parametrize("tilt", [-6, 0, 6])
@pytest.mark.parametrize(
    "title", ["Detective Word Kit 2026", "Historical Murder Mystery Word Search"]
)
@pytest.mark.parametrize("tracking", ["wide", "tight"])
def test_every_pop_layout_keeps_its_parts_safe_and_apart(
    tmp_path, arrangement, tilt, title, tracking
):
    keys = f'layout = "{arrangement}"\ntitle_tilt = {tilt}\ntitle_extrude = true\n'
    keys += f'type_tracking = "{tracking}"\n'
    layout = _pop_title(load_design(_with_keys(tmp_path, keys)), title)
    config = load_config()
    front_safe, _ = _front_region(cover_geometry(config, 100), config)
    band = _pop_regions(front_safe, arrangement, tracking == "tight")["title"]
    depth = POP_EXTRUDE_STEPS * POP_EXTRUDE_STEP_IN * 72
    covered = _tilted_bounds(_rect(layout["title_box"]), tilt, depth)
    assert _inside(covered, band) and _inside(band, front_safe)
    ribbon_text, author, badge, stage, ribbon = (
        _rect(layout[f"{part}_box"])
        for part in ("ribbon_text", "author", "badge", "stage", "ribbon")
    )
    for part in (ribbon_text, author, badge, stage):
        assert _inside(part, front_safe)  # which also keeps them off the spine
    for first, second in itertools.combinations((band, ribbon, stage, author), 2):
        assert _apart(first, second)
    # The first layout's round badge dips a corner of its square box into the author's box.
    clear_of = (band, ribbon, author) if arrangement == "card-top" else (band, ribbon)
    for other in clear_of:
        assert _apart(badge, other)


def test_the_upright_fit_box_is_the_region_itself_without_tilt_or_depth():
    region = Rect(10, 20, 400, 180)
    fitted = _upright_fit_box(region, 0, 0)
    assert (fitted.x, fitted.y, fitted.width, fitted.height) == pytest.approx((10, 20, 400, 180))


def test_card_top_puts_the_title_below_the_card_and_marks_its_largest_line(tmp_path):
    keys = 'layout = "card-top"\ntitle_accent = true\n'
    layout = _pop_title(load_design(_with_keys(tmp_path, keys)))
    assert _rect(layout["title_box"]).y < _rect(layout["stage_box"]).y
    sizes = [line["pt"] for line in layout["title_lines"]]
    assert sizes[layout["accent_line_index"]] == max(sizes)


def test_the_default_keys_keep_the_flat_upright_title(tmp_path):
    layout = _pop_title(load_design(_design(tmp_path)))
    assert layout["title_rotate_deg"] == 0 and layout["accent_line_index"] is None
    assert layout["title_shadow"] == "0.035in 0.035in 0 #1B1B1E"
    assert _rect(layout["title_box"]).y > _rect(layout["stage_box"]).y


@pytest.mark.parametrize("keys", ["title_tilt = 7\n", 'layout = "sideways"\n'])
def test_a_bad_title_key_is_refused(tmp_path, keys):
    with pytest.raises(DesignError):
        load_design(_with_keys(tmp_path, keys))


SUBTITLE = "60 Historical Word Search Puzzles in 6 Mysteries, Featuring Clues"


def test_the_default_keys_keep_the_wide_spacing(tmp_path):
    layout = _pop_title(load_design(_with_keys(tmp_path, "")), subtitle=SUBTITLE)
    assert layout["subtitle_tracking"] == 0.22 and layout["author_tracking"] == 0.3


def test_tight_tracking_narrows_the_spacing_and_the_ribbon_text_still_fits(tmp_path):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    design = load_design(_with_keys(tmp_path, 'type_tracking = "tight"\n'))
    layout = _pop_title(design, subtitle=SUBTITLE)
    tracking = layout["subtitle_tracking"]
    assert tracking < 0.22 and layout["author_tracking"] < 0.3
    assert all(line["tracking_em"] <= 0.031 for line in layout["title_lines"])
    box = _rect(layout["ribbon_text_box"])
    size = layout["subtitle_pt"]
    for line in layout["subtitle_lines"]:
        printed = stringWidth(line.upper(), BOLD_FONT, size) + len(line) * tracking * size
        assert printed <= box.width + 0.01


@pytest.mark.parametrize("arrangement", ["stack", "card-top"])
def test_the_emphasised_words_take_the_largest_line_and_the_accent(tmp_path, arrangement):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    keys = f'layout = "{arrangement}"\ntitle_accent = true\ntitle_emphasis = "Murder Mystery"\n'
    design = load_design(_with_keys(tmp_path, keys))
    layout = _pop_title(design, "Historical Murder Mystery Word Search")
    lines = layout["title_lines"]
    assert [line["text"] for line in lines] == ["HISTORICAL", "MURDER MYSTERY", "WORD SEARCH"]
    assert layout["accent_line_index"] == 1
    assert lines[1]["pt"] > max(lines[0]["pt"], lines[2]["pt"])
    box = _rect(layout["title_box"])
    for line in lines:
        width = stringWidth(line["text"], "Title-bebas-neue", 1)
        assert line["pt"] * (width + len(line["text"]) * line["tracking_em"]) <= box.width + 0.01
    assert sum(line["pt"] for line in lines) * layout["title_line_height"] <= box.height + 0.01


def test_an_emphasis_at_the_start_of_the_title_makes_two_lines(tmp_path):
    keys = 'title_accent = true\ntitle_emphasis = "cozy murder"\n'
    layout = _pop_title(load_design(_with_keys(tmp_path, keys)))
    assert [line["text"] for line in layout["title_lines"]][0] == "COZY MURDER"
    assert len(layout["title_lines"]) == 2 and layout["accent_line_index"] == 0


@pytest.mark.parametrize("phrase", ["Murder Mys", "Mystery Murder", "Cruise"])
def test_an_emphasis_that_is_not_whole_title_words_is_refused(tmp_path, phrase):
    design = load_design(_with_keys(tmp_path, f'title_emphasis = "{phrase}"\n'))
    with pytest.raises(ValueError, match="not a run of whole words"):
        _pop_title(design)


@pytest.mark.parametrize("keys", ['title_emphasis = "Cozy"\n', 'type_tracking = "tight"\n'])
def test_the_new_keys_are_refused_off_the_pop_template(tmp_path, keys):
    folder = _design(tmp_path)  # a story design
    path = folder / "design.toml"
    path.write_text(keys + path.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DesignError, match="pop"):
        load_design(folder)


@needs_edge
def test_a_tilted_card_top_cover_is_one_vector_page(tmp_path):
    keys = 'layout = "card-top"\ntitle_accent = true\ntitle_tilt = -3\ntitle_extrude = true\n'
    design = load_design(_with_keys(tmp_path, keys))
    path = tmp_path / "cover.pdf"
    render_html_cover(_book(), load_config(), "pop", "navy", "Cozy puzzles", path, design)
    reader = PdfReader(path)
    assert len(reader.pages) == 1 and len(reader.pages[0].images) == 0
    assert "COZY" in reader.pages[0].extract_text().upper()


@needs_edge
@pytest.mark.parametrize("palette", ["crimson", "sunshine"])
def test_a_pop_cover_is_one_exact_vector_page(tmp_path, palette):
    path = tmp_path / "cover.pdf"
    render_html_cover(_book(), load_config(), "pop", palette, "Cozy puzzles", path)
    reader = PdfReader(path)
    geometry = cover_geometry(load_config(), 100)
    assert len(reader.pages) == 1
    assert float(reader.pages[0].mediabox.width) == pytest.approx(geometry.width, abs=0.01)
    assert "COZY" in reader.pages[0].extract_text().upper()
    assert len(reader.pages[0].images) == 0  # rays and gradient stay vector


def test_extra_badges_hold_words_from_the_built_book_in_both_layouts(tmp_path):
    for layout in ("stack", "card-top"):
        keys = f'layout = "{layout}"\nbadges = ["format", "solutions"]\n'
        folder = tmp_path / layout
        folder.mkdir()
        design = load_design(_with_keys(folder, keys))
        layout_data = _pop_title(design, subtitle="Cozy puzzles")
        assert [pill["text"] for pill in layout_data["pills"]] == [
            "WORD SEARCH",
            "SOLUTIONS INCLUDED",
        ]
        assert layout_data["puzzle_count"] == 1
        # Each sticker stays on the card's width, and the stickers do not overlap.
        stage = _rect(layout_data["stage_box"])
        boxes = [_rect(pill["box"]) for pill in layout_data["pills"]]
        assert all(
            box.x >= stage.x - 0.01 and box.x + box.width <= stage.x + stage.width + 0.01
            for box in boxes
        )
        assert boxes[0].x + boxes[0].width <= boxes[1].x


def test_the_large_print_sticker_needs_a_large_print_book(tmp_path):
    book = BookSpec(title="T", author="A", seed=1, page_count=12, puzzles=[])
    large = load_config().for_book(None, True)
    assert _pill_texts(book, ["large-print"], large) == ["LARGE PRINT"]
    with pytest.raises(ValueError, match="needs a large print book"):
        _pill_texts(book, ["large-print"], load_config())


def test_no_badges_key_means_no_extra_stickers(tmp_path):
    layout_data = _pop_title(load_design(_with_keys(tmp_path, "")))
    assert layout_data["pills"] == []


def test_badges_need_the_pop_template(tmp_path):
    folder = _design(tmp_path)
    path = folder / "design.toml"
    path.write_text('badges = ["format"]\n' + path.read_text(encoding="utf-8"), encoding="utf-8")
    with pytest.raises(DesignError, match="pop"):
        load_design(folder)


def test_badges_that_cannot_fit_are_refused(tmp_path, monkeypatch):
    from puzzlebook.design import cover_html

    monkeypatch.setattr(cover_html, "_pill_texts", lambda book, kinds, config: ["WORD " * 30])
    design = load_design(_with_keys(tmp_path, 'badges = ["format"]\n'))
    with pytest.raises(ValueError, match="do not fit"):
        _pop_title(design, subtitle="Cozy puzzles")
