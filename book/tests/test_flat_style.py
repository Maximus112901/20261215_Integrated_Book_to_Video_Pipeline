"""The flat cover style, its colour checks and the model-traced art gate (ADR 0023)."""

import hashlib
from pathlib import Path

import pytest
from pypdf import PdfReader

from puzzlebook.config import load_config
from puzzlebook.core.cover_pdf import PALETTES
from puzzlebook.core.pdf import FONT_DIR
from puzzlebook.design import DesignError, load_design, render_html_cover
from puzzlebook.design.colour import ciede2000, contrast_ratio, nearest_colour
from puzzlebook.design.cover_html import cover_html_page, load_template
from tests.test_design_folder import _book, needs_edge

ART = (
    '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
    '<g fill="#16265C"><rect width="10" height="6"/></g>'
    '<path d="M0 0h4v4z" fill="#F2321F"/><path d="M1 1h1" fill="none" stroke="none"/></svg>'
)
PALETTE_KEYS = 'art_palette = ["#16265C", "#F2321F", "#FFF6E0"]\nart_clue = "#F2321F"\n'
COLOURS = {
    "background": "#FFB530",
    "accent": "#16265C",
    "text": "#1B1B1E",
    "on_accent": "#FFF6E0",
}
PART = (
    '[[asset.part]]\nname = "liner"\nmodel = "FLUX.2 klein 4B fp8"\n'
    'model_licence = "{model_licence}"\nseed = 401\nprompt = "a cruise ship, flat colours"\n'
    'reference = "{reference}"\ntracer = "vtracer 0.6.15"\n'
)


def _flat(
    tmp_path: Path,
    *,
    svg: str = ART,
    keys: str = PALETTE_KEYS,
    style: str = "flat",
    template: str = "pop",
    colours: dict | None = None,
) -> Path:
    folder = tmp_path / "designs" / "flat"
    folder.mkdir(parents=True)
    table = "".join(
        f'{name} = "{value}"\n' for name, value in {**COLOURS, **(colours or {})}.items()
    )
    (folder / "design.toml").write_text(
        f'template = "{template}"\nstyle = "{style}"\ntitle_font = "bebas-neue"\n'
        f'art = "art.svg"\n{keys}[colours]\n{table}',
        encoding="utf-8",
    )
    (folder / "art.svg").write_text(svg, encoding="utf-8")
    _licence(folder, "claude-drawn")
    return folder


def _licence(folder: Path, licence: str, parts: str = "") -> None:
    (folder / "LICENCES.toml").write_text(
        f'[[asset]]\nfile = "art.svg"\nsource = "test"\nlicence = "{licence}"\n'
        f"commercial_use = true\n{parts}",
        encoding="utf-8",
    )


def _traced(tmp_path: Path, model_licence="Apache-2.0", reference="liner.png") -> Path:
    folder = _flat(tmp_path)
    (folder / "reference").mkdir()
    (folder / "reference" / "liner.png").write_bytes(b"reference image")
    _licence(folder, "model-traced", PART.format(model_licence=model_licence, reference=reference))
    return folder


def test_contrast_runs_from_1_to_21():
    assert contrast_ratio("#000000", "#FFFFFF") == pytest.approx(21)
    assert contrast_ratio("#777777", "#777777") == pytest.approx(1)
    assert contrast_ratio("#FFFFFF", "#767676") == pytest.approx(4.54, abs=0.01)


# Test pairs published with Sharma, Wu and Dalal's implementation notes (rows as listed there).
@pytest.mark.parametrize(
    ("first", "second", "expected"),
    [
        ((50, 2.6772, -79.7751), (50, 0, -82.7485), 2.0425),
        ((50, 3.1571, -77.2803), (50, 0, -82.7485), 2.8615),
        ((50, 2.8361, -74.0200), (50, 0, -82.7485), 3.4412),
        ((50, 0, 0), (50, -1, 2), 2.3669),
        ((50, -0.0010, 2.4900), (50, 0.0009, -2.4900), 4.8045),
        ((50, 2.5, 0), (73, 25, -18), 27.1492),
        ((60.2574, -34.0099, 36.2677), (60.4626, -34.1751, 39.4387), 1.2644),
        ((2.0776, 0.0795, -1.1350), (0.9033, -0.0636, -0.5514), 0.9082),
    ],
)
def test_ciede2000_matches_the_published_pairs(first, second, expected):
    assert ciede2000(first, second) == pytest.approx(expected, abs=0.0001)


def test_nearest_colour_picks_the_closest_by_eye():
    assert nearest_colour("#F03020", ["#16265C", "#F2321F", "#FFF6E0"]) == "#F2321F"


def test_a_clean_flat_design_loads(tmp_path):
    assert load_design(_flat(tmp_path)).settings.style == "flat"


@pytest.mark.parametrize(
    ("inner", "message"),
    [
        ('<rect fill="#16265C" stroke="#1B1B1E"/>', "outlines"),
        ('<g stroke="#1B1B1E"><rect fill="#16265C"/></g>', "outlines"),
        ('<rect fill="#16265C" style="stroke:#000"/>', "'style' attribute"),
        ("<style>rect{stroke:#000}</style>", "<style>"),
        ('<defs><linearGradient id="g"/></defs>', "<linearGradient>"),
        ('<defs><radialGradient id="g"/></defs>', "<radialGradient>"),
        ('<filter id="f"/>', "<filter>"),
        ('<mask id="m"/>', "<mask>"),
        ('<rect fill="#16265C" opacity="0.5"/>', "see-through"),
        ('<rect fill="#00FF00"/>', "not in art_palette"),
        ('<rect fill="red"/>', "not in art_palette"),
        ('<rect width="2" height="2"/>', "prints black"),
    ],
)
def test_flat_art_with_an_outline_effect_or_stray_colour_is_refused(tmp_path, inner, message):
    svg = f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">{inner}</svg>'
    with pytest.raises(DesignError, match=message):
        load_design(_flat(tmp_path, svg=svg))


@pytest.mark.parametrize(
    ("colours", "keys", "message"),
    [
        ({"text": "#FF8A3D"}, PALETTE_KEYS, "contrast"),
        ({"on_accent": "#1B1B1E"}, PALETTE_KEYS, "contrast"),
        (
            {"accent": "#FFD23F", "on_accent": "#1B1B1E"},
            "title_accent = true\n" + PALETTE_KEYS,
            "accent .title line",
        ),
        ({"background": "#1E88D8", "text": "#000000"}, 'art_palette = ["#1E6FB8"]\n', "too close"),
        ({}, 'art_palette = ["#16265C"]\nart_clue = "#F2321F"\n', "one of the art_palette"),
        ({"accent": "#D7263D"}, PALETTE_KEYS, "close to the accent"),
        ({}, "", "needs art_palette"),
        ({}, "title_extrude = true\n" + PALETTE_KEYS, "title_extrude"),
        ({}, 'art_palette = ["navy"]\n', "#RRGGBB"),
    ],
)
def test_flat_colours_that_do_not_read_are_refused(tmp_path, colours, keys, message):
    with pytest.raises(DesignError, match=message):
        load_design(_flat(tmp_path, colours=colours, keys=keys))


def test_flat_needs_the_pop_template(tmp_path):
    with pytest.raises(DesignError, match="pop"):
        load_design(_flat(tmp_path, template="story"))


def test_the_flat_checks_leave_an_outlined_design_alone(tmp_path):
    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 10">'
        '<rect fill="#1E6FB8" stroke="#1B1B1E" opacity="0.5"/></svg>'
    )
    folder = _flat(tmp_path, svg=svg, style="outlined", colours={"background": "#1E88D8"})
    assert load_design(folder).settings.style == "outlined"


def test_the_default_pop_page_is_the_one_from_before_the_flat_style():
    html = cover_html_page(
        _book(), load_config(), load_template("pop"), PALETTES["crimson"], "Cozy puzzles", None
    )
    digest = hashlib.sha256(html.replace(FONT_DIR.as_uri(), "FONTS").encode()).hexdigest()
    assert digest == "39a8bbd8dbe2a7f3f83ea9e0d646efcbd599303317c644a4ba60b358bbd7af1d"


def test_the_flat_page_drops_the_gradient_the_outlines_and_the_card(tmp_path):
    design = load_design(_flat(tmp_path))
    html = cover_html_page(
        _book(), load_config(), load_template("pop"), design.palette, "Cozy puzzles", design
    )
    flat_rules = html.split('/* style = "flat"')[1].split("</style>")[0]
    assert ".cover { background: #FFB530; }" in flat_rules
    assert "text-shadow: none" in flat_rules
    assert ".stage { background: none; border: none;" in flat_rules
    assert ".badge { border: none; box-shadow: none; }" in flat_rules


def test_the_flat_style_moves_no_part_of_the_cover(tmp_path):
    from tests.test_pop_cover import _pop_title

    flat = _pop_title(load_design(_flat(tmp_path)))
    outlined = _pop_title(load_design(_flat(tmp_path / "other", style="outlined")))
    boxes = [key for key in flat if key.endswith("_box")]
    assert boxes and all(flat[key] == outlined[key] for key in boxes)


def test_traced_art_lists_its_model_and_seed(tmp_path):
    design = load_design(_traced(tmp_path))
    assert any(
        "art.svg: model-traced (liner: FLUX.2 klein 4B fp8, Apache-2.0, seed 401)" in line
        for line in design.licences
    )


def test_a_changed_reference_image_changes_the_design_hash(tmp_path):
    folder = _traced(tmp_path)
    before = load_design(folder).design_hash
    (folder / "reference" / "liner.png").write_bytes(b"another image")
    assert load_design(folder).design_hash != before


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"model_licence": "flux-non-commercial-license"}, "not allowed"),
        ({"reference": "missing.png"}, "reference must be"),
        ({"reference": "../art.svg"}, "reference must be"),
    ],
)
def test_traced_art_with_a_bad_part_is_refused(tmp_path, kwargs, message):
    with pytest.raises(DesignError, match=message):
        load_design(_traced(tmp_path, **kwargs))


def test_traced_art_without_a_part_is_refused(tmp_path):
    folder = _flat(tmp_path)
    _licence(folder, "model-traced")
    with pytest.raises(DesignError, match="needs one"):
        load_design(folder)


def test_model_parts_cannot_hide_under_another_licence(tmp_path):
    folder = _traced(tmp_path)
    _licence(folder, "claude-drawn", PART.format(model_licence="Apache-2.0", reference="liner.png"))
    with pytest.raises(DesignError, match="must be 'model-traced'"):
        load_design(folder)


@needs_edge
def test_a_flat_cover_is_one_vector_page(tmp_path):
    path = tmp_path / "cover.pdf"
    design = load_design(_traced(tmp_path))
    render_html_cover(_book(), load_config(), "pop", "navy", "Cozy puzzles", path, design)
    reader = PdfReader(path)
    assert len(reader.pages) == 1 and len(reader.pages[0].images) == 0
    assert "COZY" in reader.pages[0].extract_text().upper()


LIKENESS = """[asset.likeness]
checked_on = 2026-12-04
checked_by = "{checked_by}"
compared_with = "{compared_with}"
result = "{result}"
"""
WHOLE = """scope = "composition"
"""
REDRAWN = (
    WHOLE
    + """method = "redraw"
"""
)


def _composition(
    tmp_path: Path,
    *,
    keys: str = WHOLE,
    likeness: bool = True,
    licence: str = "model-traced",
    **record,
) -> Path:
    folder = _traced(tmp_path)
    fields = {"checked_by": "owner", "compared_with": "saved pages", "result": "unlike"} | record
    parts = PART.format(model_licence="Apache-2.0", reference="liner.png") + keys
    _licence(folder, licence, parts + (LIKENESS.format(**fields) if likeness else ""))
    return folder


def test_a_checked_composition_names_its_method_and_who_checked(tmp_path):
    line = load_design(_composition(tmp_path, keys=REDRAWN)).licences[-1]
    assert "seed 401, composition, redraw by vtracer 0.6.15)" in line
    assert line.endswith("likeness checked by owner on 2026-12-04")


def test_an_object_part_needs_no_likeness_and_keeps_its_old_line(tmp_path):
    design = load_design(_traced(tmp_path))
    assert design.licences[-1].endswith("Apache-2.0, seed 401) (test)")


def test_a_composition_without_a_likeness_record_is_refused(tmp_path):
    with pytest.raises(DesignError, match="likeness"):
        load_design(_composition(tmp_path, likeness=False))


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"checked_by": "Claude Code"}, "checked_by"),
        ({"checked_by": "claude"}, "only the owner may sign"),
        ({"result": "alike"}, "result"),
        ({"compared_with": "  "}, "compared_with"),
        ({"keys": WHOLE.replace("composition", "sketch")}, "scope"),
        ({"keys": WHOLE.replace("composition", "scene")}, "may not hold a case scene"),
        ({"keys": REDRAWN.replace("redraw", "paste")}, "method"),
        ({"licence": "claude-drawn"}, "must be 'model-traced'"),
    ],
)
def test_a_bad_composition_record_is_refused(tmp_path, kwargs, message):
    with pytest.raises(DesignError, match=message):
        load_design(_composition(tmp_path, **kwargs))


def test_a_redraw_still_needs_its_reference(tmp_path):
    folder = _composition(tmp_path, keys=REDRAWN)
    (folder / "reference" / "liner.png").unlink()
    with pytest.raises(DesignError, match="reference must be"):
        load_design(folder)


def test_a_changed_likeness_record_changes_the_design_hash(tmp_path):
    before = load_design(_composition(tmp_path)).design_hash
    after = load_design(_composition(tmp_path / "other", compared_with="more pages")).design_hash
    assert before != after


POLISH = (
    '[asset.part.polish]\ntool = "Gemini (Nano Banana)"\nrun_by = "owner"\n'
    'image = "{image}"\nprompt = "polish the edges"\n'
    'terms_url = "{url}"\nterms_accessed = 2026-12-15\n'
)


def _polished(
    tmp_path: Path, *, image="liner-polished.png", url="https://example.com/terms", extra=""
) -> Path:
    folder = _flat(tmp_path)
    (folder / "reference").mkdir()
    (folder / "reference" / "liner.png").write_bytes(b"reference image")
    (folder / "reference" / "liner-polished.png").write_bytes(b"polished image")
    part = PART.format(model_licence="Apache-2.0", reference="liner.png") + extra
    _licence(folder, "model-traced", part + POLISH.format(image=image, url=url))
    return folder


def test_a_polish_record_loads_and_is_named_in_the_licence_line(tmp_path):
    design = load_design(_polished(tmp_path))
    assert "polished in Gemini (Nano Banana)" in design.licences[-1]


def test_the_polished_picture_is_part_of_the_design_hash(tmp_path):
    folder = _polished(tmp_path)
    before = load_design(folder).design_hash
    (folder / "reference" / "liner-polished.png").write_bytes(b"another polish")
    assert load_design(folder).design_hash != before


@pytest.mark.parametrize(
    ("image", "url", "message"),
    [
        ("missing.png", "https://example.com/terms", "polish image"),
        ("../liner.png", "https://example.com/terms", "polish image"),
        ("liner-polished.png", "http://example.com/terms", "https"),
    ],
)
def test_a_bad_polish_record_is_refused(tmp_path, image, url, message):
    with pytest.raises(DesignError, match=message):
        load_design(_polished(tmp_path, image=image, url=url))


def test_a_polish_on_the_series_character_is_refused(tmp_path):
    folder = _polished(tmp_path, extra='character = "auburn-curls"\n')
    with pytest.raises(DesignError, match="cover or a thumbnail only"):
        load_design(folder)
