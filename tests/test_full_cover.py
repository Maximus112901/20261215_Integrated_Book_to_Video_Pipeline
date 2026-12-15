"""The full cover template (ADR 0028): its design keys, layout, pixel checks and one real build."""

from pathlib import Path

import pytest
from PIL import Image, ImageDraw
from pypdf import PdfReader

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.cover_pdf import Palette, _front_region, back_text_area
from puzzlebook.core.layout import POINTS_PER_INCH
from puzzlebook.core.pdf import register_fonts
from puzzlebook.design import DesignError, load_design, render_html_cover, story_subtitle
from puzzlebook.design.cover_html import _full_layout, cover_html_page, load_template
from puzzlebook.design.flat_style import ray_colour
from puzzlebook.design.full_check import FullRegions, art_page, colour_shares, judge_art
from puzzlebook.puzzles.base import Rect
from tests.test_design_folder import _book, needs_edge
from tests.test_export import _edge_export, _pasted_book
from tests.test_pop_cover import _inside

FIELD, INK = "#11656B", "#FFFFFF"
CREAM, YELLOW, DARK = "#FFF6E0", "#FFC93C", "#0B2E33"
PALETTE = Palette(background=FIELD, accent=YELLOW, text=INK, on_accent="#1B1B1E")
# The art box is 6.125 x 9.25 in; the shapes stay low and clear of the side edges.
CLEAR_ART = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 612 925" '
    f'preserveAspectRatio="xMidYMax slice"><rect x="150" y="560" width="300" height="200" '
    f'fill="{DARK}"/></svg>'
)


def _full(tmp_path: Path, *, svg: str = CLEAR_ART, keys: str = "", template: str = "full") -> Path:
    folder = tmp_path / "designs" / "front"
    folder.mkdir(parents=True)
    (folder / "design.toml").write_text(
        f'template = "{template}"\nstyle = "flat"\ntitle_font = "bebas-neue"\nart = "art.svg"\n'
        f'art_palette = ["{CREAM}", "{DARK}", "{YELLOW}"]\n{keys}'
        f'[colours]\nbackground = "{FIELD}"\naccent = "{YELLOW}"\ntext = "{INK}"\n'
        'on_accent = "#1B1B1E"\n',
        encoding="utf-8",
    )
    (folder / "art.svg").write_text(svg, encoding="utf-8")
    (folder / "LICENCES.toml").write_text(
        '[[asset]]\nfile = "art.svg"\nsource = "test"\nlicence = "claude-drawn"\n'
        "commercial_use = true\n",
        encoding="utf-8",
    )
    return folder


def test_a_full_design_loads_with_its_own_keys(tmp_path):
    keys = 'title_zone = 0.35\nbadge = "left"\nauthor_ground = true\ntitle_accent = true\n'
    settings = load_design(_full(tmp_path, keys=keys)).settings
    assert (settings.title_zone, settings.badge, settings.author_ground) == (0.35, "left", True)


@pytest.mark.parametrize(
    ("keys", "message"),
    [
        ('layout = "stack"\n', "has no layout"),
        ("title_tilt = 2\n", "has no title_tilt"),
        ("title_extrude = false\n", "has no title_extrude"),
        ("title_zone = 0.2\n", "title_zone"),
        ("title_zone = 0.6\n", "title_zone"),
        ('badge = "top"\n', "badge"),
    ],
)
def test_a_full_design_refuses_keys_it_cannot_use(tmp_path, keys, message):
    with pytest.raises(DesignError, match=message):
        load_design(_full(tmp_path, keys=keys))


def test_the_full_keys_are_refused_on_pop(tmp_path):
    with pytest.raises(DesignError, match='badge need template = "full"'):
        load_design(_full(tmp_path, keys='badge = "left"\n', template="pop"))


@pytest.mark.parametrize("gone", ['style = "flat"\n', 'art = "art.svg"\n'])
def test_a_full_design_needs_flat_style_and_art(tmp_path, gone):
    folder = _full(tmp_path)
    path = folder / "design.toml"
    path.write_text(path.read_text(encoding="utf-8").replace(gone, ""), encoding="utf-8")
    with pytest.raises(DesignError, match="needs style"):
        load_design(folder)


def test_the_full_art_must_pass_the_flat_checks(tmp_path):
    outlined = CLEAR_ART.replace("<rect ", '<rect stroke="#000000" ')
    with pytest.raises(DesignError, match="outlines"):
        load_design(_full(tmp_path, svg=outlined))


@pytest.mark.parametrize("template", ["pop", "full"])
def test_the_full_template_needs_a_full_design(tmp_path, template):
    design = None if template == "full" else load_design(_full(tmp_path, template="pop"))
    with pytest.raises(DesignError, match="needs a design folder"):
        cover_html_page(_book(), load_config(), load_template("full"), PALETTE, None, design)


def _page(tmp_path, keys: str = "") -> str:
    design = load_design(_full(tmp_path, keys=keys))
    return cover_html_page(
        _book(), load_config(), load_template("full"), design.palette, None, design
    )


def test_a_subtitle_too_long_for_story_still_builds_a_full_cover(tmp_path):
    subtitle = " ".join(["Cozy Cases Through the Ages"] * 5)
    config = load_config()
    register_fonts(config)
    with pytest.raises(ValueError, match="does not fit"):
        story_subtitle(subtitle, config, cover_geometry(config, 100))
    design = load_design(_full(tmp_path))
    template = load_template("full")
    page = cover_html_page(_book(), config, template, design.palette, subtitle, design)
    assert 'class="subtitle"' in page


def test_a_full_cover_has_rays_behind_its_art_unless_switched_off(tmp_path):
    wedge = f'fill="{ray_colour(FIELD)}"'
    page = _page(tmp_path / "on")
    assert page.index(wedge) < page.index('class="art"')
    assert wedge not in _page(tmp_path / "off", keys="rays = false\n")


def test_words_must_still_read_on_the_rays(tmp_path):
    # Black on this teal is just over 3:1; on the darker wedge it falls under.
    folder = _full(tmp_path)
    path = folder / "design.toml"
    black = path.read_text(encoding="utf-8").replace(INK, "#000000")
    path.write_text(black, encoding="utf-8")
    with pytest.raises(DesignError, match="contrast"):
        load_design(folder)
    path.write_text("rays = false\n" + black, encoding="utf-8")
    assert load_design(folder).settings.rays is False


def _layout(tmp_path, zone: float, subtitle: str | None = "Cozy Cases Through the Ages"):
    config = load_config()
    register_fonts(config)
    geometry = cover_geometry(config, 100)
    inset = config.kdp.cover.text_inside_trim_in * POINTS_PER_INCH
    margin = config.kdp.cover.barcode_margin_in * POINTS_PER_INCH
    design = load_design(_full(tmp_path, keys=f"title_zone = {zone}\nauthor_ground = true\n"))
    book = _book().model_copy(update={"title": "Historical Murder Mystery Word Search"})
    layout = _full_layout(
        book,
        config,
        geometry,
        subtitle,
        design,
        "A short blurb.",
        back_text_area(geometry.back, inset, margin),
    )
    return layout, geometry, _front_region(geometry, config)[0]


@pytest.mark.parametrize("zone", [0.30, 0.42, 0.50])
def test_the_words_stay_safe_and_the_art_runs_from_the_fold_to_the_bleed(tmp_path, zone):
    layout, geometry, front_safe = _layout(tmp_path, zone)
    regions = layout["regions"]
    assert regions.art == Rect(
        geometry.front.x, 0, geometry.width - geometry.front.x, geometry.height
    )
    assert regions.title_zone.y == pytest.approx(
        geometry.front.y + geometry.front.height * (1 - zone)
    )
    assert _inside(regions.subtitle, regions.title_zone)
    assert _inside(regions.subtitle, front_safe) and _inside(regions.author, front_safe)
    assert regions.ground_height > regions.author.y + regions.author.height
    stack = sum(line["pt"] for line in layout["title_lines"]) * layout["title_line_height"]
    assert stack <= float(layout["title_box"]["height"]) * POINTS_PER_INCH + 0.1
    badge_top = float(layout["badge"]["box"]["bottom"]) + float(layout["badge"]["box"]["height"])
    assert badge_top * POINTS_PER_INCH < regions.title_zone.y


def test_without_a_subtitle_the_title_takes_the_whole_zone(tmp_path):
    with_subtitle, *_ = _layout(tmp_path / "with", 0.42)
    without, *_ = _layout(tmp_path / "without", 0.42, subtitle=None)
    assert without["regions"].subtitle is None and without["subtitle_box"] is None
    assert float(without["title_box"]["height"]) > float(with_subtitle["title_box"]["height"])


# A 200 x 300 pt art box drawn at one pixel per point: the title zone is the top 100 rows, the
# front panel stops 9 pt inside the top, right and bottom (the bleed).
REGIONS = FullRegions(
    art=Rect(0, 0, 200, 300),
    trim=Rect(0, 9, 191, 282),
    title_zone=Rect(0, 200, 200, 100),
    author=Rect(50, 30, 100, 20),
    subtitle=None,
    ground_height=0,
)


def _picture(*shapes: tuple[int, int, int, int, str]) -> Image.Image:
    """The field with rectangles (left, top, width, height, colour) on it."""
    image = Image.new("RGB", (200, 300), FIELD)
    draw = ImageDraw.Draw(image)
    for left, top, width, height, colour in shapes:
        draw.rectangle((left, top, left + width - 1, top + height - 1), fill=colour)
    return image


def test_art_clear_of_the_zone_the_words_and_the_edges_passes_without_a_warning():
    assert judge_art(_picture((40, 150, 100, 50, DARK)), PALETTE, REGIONS) == []


def test_a_title_zone_under_99_point_5_percent_field_is_refused():
    # The zone holds 20000 pixels: 80 is 0.4 %, 120 is 0.6 %.
    judge_art(_picture((40, 40, 80, 1, CREAM)), PALETTE, REGIONS)
    with pytest.raises(DesignError, match="Title zone.*99.4%.*#FFF6E0"):
        judge_art(_picture((40, 40, 120, 1, CREAM)), PALETTE, REGIONS)


def test_a_colour_a_hair_from_the_field_counts_as_the_field():
    judge_art(_picture((40, 40, 100, 20, "#12666C")), PALETTE, REGIONS)


@pytest.mark.parametrize(("width", "refused"), [(1, False), (3, True)])
def test_a_light_colour_behind_the_author_matters_from_2_percent(width, refused):
    # The author box is 100 x 20 pt at the foot: a 1 px column is 1 %, a 3 px column 3 %.
    picture = _picture((60, 250, width, 20, CREAM))
    if refused:
        with pytest.raises(DesignError, match="Behind the author line: #FFF6E0"):
            judge_art(picture, PALETTE, REGIONS)
    else:
        judge_art(picture, PALETTE, REGIONS)


def test_a_dark_colour_behind_the_author_is_fine():
    assert judge_art(_picture((40, 240, 120, 30, DARK)), PALETTE, REGIONS) == []


def test_art_at_the_outer_edge_and_at_the_fold_only_warns():
    right = judge_art(_picture((185, 150, 15, 60, DARK)), PALETTE, REGIONS)
    assert len(right) == 1 and "outer side trim edge" in right[0]
    fold = judge_art(_picture((0, 150, 4, 60, DARK)), PALETTE, REGIONS)
    assert len(fold) == 1 and "spine fold" in fold[0]
    bottom = judge_art(_picture((40, 290, 60, 10, DARK)), PALETTE, REGIONS)
    assert len(bottom) == 1 and "bottom trim edge" in bottom[0]


def test_colour_shares_counts_near_colours_together():
    shares = colour_shares(_picture((0, 0, 200, 150, "#12666C")))
    assert len(shares) == 1 and shares[0][1] == 1


def test_the_art_page_draws_the_ground_strip():
    page = art_page(
        CLEAR_ART, FIELD, FullRegions(**{**vars(REGIONS), "ground_height": 30}), 200, 300
    )
    assert f"height:30px;background:{FIELD}" in page and CLEAR_ART in page


@needs_edge
def test_a_full_cover_is_one_vector_page_with_an_empty_barcode_half(tmp_path):
    config = load_config()
    path = tmp_path / "cover.pdf"
    design = load_design(_full(tmp_path, keys="author_ground = true\n"))
    build = render_html_cover(_book(), config, "full", "navy", "Cozy puzzles", path, design)
    assert build.warnings == ()
    reader = PdfReader(path)
    page = reader.pages[0]
    geometry = cover_geometry(config, _book().page_count)
    assert len(reader.pages) == 1 and len(page.images) == 0
    assert float(page.mediabox.width) == pytest.approx(geometry.width, abs=0.01)
    assert float(page.mediabox.height) == pytest.approx(geometry.height, abs=0.01)
    fonts = [font.get_object() for font in page["/Resources"]["/Font"].values()]
    assert fonts and all(font["/Subtype"] != "/Type1" for font in fonts)
    limit = geometry.back.y + geometry.back.height / 2 + config.kdp.cover.barcode_margin_in * 72
    low_text = []

    def visit(text, cm, text_matrix, _font, _size):
        x_position = cm[0] * text_matrix[4] + cm[4] - float(page.mediabox.left)
        y_position = cm[3] * text_matrix[5] + cm[5] - float(page.mediabox.bottom)
        if text.strip() and x_position < geometry.spine.x and y_position < limit:
            low_text.append(text)

    page.extract_text(visitor_text=visit)
    assert low_text == []
    # Letter-spaced text extracts with gaps, so compare without them.
    assert "COZYPUZZLES" in page.extract_text().upper().replace(" ", "")


@needs_edge
def test_edge_export_refuses_a_full_title_zone_before_writing(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    high = CLEAR_ART.replace('y="560"', 'y="20"')
    folder = _full(tmp_path, svg=high)
    assert _edge_export(db, tmp_path / "out", "--design", str(folder), "--chatbot", "Bot") == 1
    assert "Title zone" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
    main([*db, "disclosure", "--book", "garden"])
    assert "images: No" in capsys.readouterr().out


@needs_edge
def test_edge_export_prints_the_full_covers_warnings(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    wide = CLEAR_ART.replace('x="150"', 'x="0"')
    folder = _full(tmp_path, svg=wide)
    assert _edge_export(db, tmp_path / "out", "--design", str(folder), "--chatbot", "Bot") == 0
    assert "Warning: cover: art at the spine fold" in capsys.readouterr().out


def test_a_full_template_without_a_design_is_refused_before_any_event(tmp_path, capsys):
    db = _pasted_book(tmp_path)
    assert _edge_export(db, tmp_path / "out", "--template", "full", "--chatbot", "Bot") == 1
    assert "needs a design folder" in capsys.readouterr().err
    assert not (tmp_path / "out").exists()
