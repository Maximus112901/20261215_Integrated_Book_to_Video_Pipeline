"""The per-book design folder and its commercial-use gate (ADR 0020)."""

from pathlib import Path

import pytest
from pypdf import PdfReader

from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.design import DesignError, load_design, render_html_cover
from puzzlebook.design.design_folder import font_catalogue
from puzzlebook.design.edge import EDGE_PATHS
from tests.demo_words import word_lists

SVG = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
    '<rect width="10" height="10" fill="#E8742C"/></svg>'
)
needs_edge = pytest.mark.skipif(
    not any(path.is_file() for path in EDGE_PATHS), reason="Microsoft Edge is not installed"
)


def _design(
    tmp_path: Path,
    *,
    svg: str = SVG,
    licence: str = "claude-drawn",
    commercial="true",
    font: str = "bebas-neue",
    with_entry: bool = True,
) -> Path:
    folder = tmp_path / "designs" / "demo"
    folder.mkdir(parents=True)
    (folder / "design.toml").write_text(
        f'template = "story"\ntitle_font = "{font}"\nart = "art.svg"\n'
        '[colours]\nbackground = "#1E1014"\naccent = "#E8742C"\n'
        'text = "#F3E6D0"\non_accent = "#1E1014"\n',
        encoding="utf-8",
    )
    (folder / "art.svg").write_text(svg, encoding="utf-8")
    entry = (
        f'[[asset]]\nfile = "art.svg"\nsource = "test"\nlicence = "{licence}"\n'
        f"commercial_use = {commercial}\n"
        if with_entry
        else ""
    )
    (folder / "LICENCES.toml").write_text(entry, encoding="utf-8")
    return folder


def test_every_bundled_font_has_its_files_and_a_commercial_licence():
    for font in font_catalogue().values():
        assert font.commercial_use and font.licence == "OFL-1.1"
        assert (Path("puzzlebook/assets/fonts") / font.file).is_file()
        assert (Path("puzzlebook/assets/fonts") / font.licence_file).is_file()


def test_a_cleared_design_loads_and_lists_its_licences(tmp_path):
    design = load_design(_design(tmp_path))
    assert design.font.id == "bebas-neue" and design.art_svg is not None
    assert any("bebas-neue: OFL-1.1" in line for line in design.licences)
    assert any("art.svg: claude-drawn" in line for line in design.licences)


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"font": "comic-sans"}, "not a bundled, licensed font"),
        ({"with_entry": False}, "no entry for the art file"),
        ({"licence": "all-rights-reserved"}, "not cleared for commercial print"),
        ({"commercial": "false"}, "not cleared for commercial print"),
    ],
)
def test_a_font_or_art_without_clearance_is_refused(tmp_path, kwargs, message):
    with pytest.raises(DesignError, match=message):
        load_design(_design(tmp_path, **kwargs))


@pytest.mark.parametrize(
    "bad",
    [
        '<svg xmlns="http://www.w3.org/2000/svg"><script>alert(1)</script></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><image href="#a"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><use href="http://x.test/a.svg#b"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><rect onload="x()"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><rect fill="url(https://x.test/p)"/></svg>',
        '<svg xmlns="http://www.w3.org/2000/svg"><style>@import "x.css";</style></svg>',
        '<!DOCTYPE svg [<!ENTITY a "b">]><svg xmlns="http://www.w3.org/2000/svg"/>',
        "<svg",
    ],
)
def test_hostile_or_broken_art_is_refused(tmp_path, bad):
    with pytest.raises(DesignError):
        load_design(_design(tmp_path, svg=bad))


def test_local_fragment_references_are_allowed(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg"><defs><linearGradient id="g"/></defs>'
        '<rect fill="url(#g)"/></svg>'
    )
    assert load_design(_design(tmp_path, svg=svg)).art_svg


def test_art_cannot_name_a_file_outside_its_folder(tmp_path):
    folder = _design(tmp_path)
    text = (folder / "design.toml").read_text(encoding="utf-8").replace("art.svg", "../x.svg")
    (folder / "design.toml").write_text(text, encoding="utf-8")
    with pytest.raises(DesignError, match="inside"):
        load_design(folder)


def test_changing_the_art_changes_the_design_hash(tmp_path):
    folder = _design(tmp_path)
    before = load_design(folder).design_hash
    (folder / "art.svg").write_text(SVG.replace("E8742C", "D7263D"), encoding="utf-8")
    assert load_design(folder).design_hash != before


def _book() -> BookSpec:
    return BookSpec(
        title="Cozy Murder Mystery Word Search",
        author="Test Author",
        seed=5,
        page_count=100,
        params={"size": 13},
        puzzles=[PuzzleContent(subtheme="Set 1", words=word_lists(1)[0])],
    )


@needs_edge
def test_a_story_cover_is_one_exact_page_with_embedded_fonts_and_no_art_in_the_barcode_half(
    tmp_path,
):
    design = load_design(_design(tmp_path))
    path = tmp_path / "cover.pdf"
    render_html_cover(_book(), load_config(), "story", "", None, path, design)
    reader = PdfReader(path)
    geometry = cover_geometry(load_config(), 100)
    assert len(reader.pages) == 1
    assert float(reader.pages[0].mediabox.width) == pytest.approx(geometry.width, abs=0.01)
    fonts = reader.pages[0]["/Resources"]["/Font"].values()
    assert fonts
    for font in fonts:
        font = font.get_object()
        descriptor = (
            font.get("/FontDescriptor")
            or font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
        )
        assert any(key in descriptor.get_object() for key in ("/FontFile2", "/FontFile3"))
    assert "COZY" in reader.pages[0].extract_text().upper()
    # Grain and grid are vector: no raster, so KDP's 300 DPI rule has nothing to measure.
    assert len(reader.pages[0].images) == 0


@needs_edge
def test_cli_uses_the_design_folder_and_prints_its_licences(tmp_path, capsys):
    db = str(tmp_path / "test.db")
    base = ["--db", db]
    main(
        [
            *base,
            "new-book",
            "--slug",
            "demo",
            "--title",
            "T",
            "--author",
            "A",
            "--theme",
            "Camping",
            "--seed",
            "1",
            "--puzzles",
            "16",
        ]
    )
    main(
        [
            *base,
            "type-list",
            "--book",
            "demo",
            "--subtheme",
            "Set",
            "--words",
            ",".join(word_lists(1)[0]),
        ]
    )
    capsys.readouterr()
    folder = _design(tmp_path)
    command = [
        *base,
        "html-cover",
        "--book",
        "demo",
        "--design",
        str(folder),
        "--chatbot",
        "Claude Code (claude-sonnet-5-5)",
        "--out",
        str(tmp_path),
    ]
    assert main(command) == 0
    out = capsys.readouterr().out
    assert "Licence: font bebas-neue: OFL-1.1" in out and "images = YES" in out
    # A design with an uncleared asset stops the build before anything is recorded or written.
    (folder / "LICENCES.toml").write_text("", encoding="utf-8")
    (tmp_path / "cover.pdf").unlink()
    assert main(command) == 1
    assert "no entry for the art file" in capsys.readouterr().out
    assert not (tmp_path / "cover.pdf").exists()


def test_the_title_is_sized_with_the_design_font_in_capitals(tmp_path):
    from reportlab.pdfbase.pdfmetrics import stringWidth

    from puzzlebook.core.pdf import register_fonts
    from puzzlebook.design.cover_html import _story_layout

    config = load_config()
    register_fonts(config)
    geometry = cover_geometry(config, 100)
    narrow = load_design(_design(tmp_path))
    wide = load_design(_design(tmp_path / "wide", font="oswald-bold"))
    narrow_layout = _story_layout(_book(), config, geometry, None, narrow)
    wide_layout = _story_layout(_book(), config, geometry, None, wide)
    assert all(line == line.upper() for line in narrow_layout["title_lines"])
    assert (
        narrow_layout["title_pt"] >= wide_layout["title_pt"]
    )  # a narrower face never fits smaller
    width_in = float(narrow_layout["title_box"]["width"])
    for line in narrow_layout["title_lines"]:  # measured with the font the page prints
        assert stringWidth(line, "Title-bebas-neue", narrow_layout["title_pt"]) <= width_in * 72
