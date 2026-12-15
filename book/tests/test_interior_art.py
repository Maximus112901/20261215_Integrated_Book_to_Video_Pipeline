"""Traced grey art in a story book's interior: tag objects and case pictures (ADR 0024)."""

import importlib.util
import json
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path

import pytest
from pypdf import PdfReader
from reportlab.pdfgen.canvas import Canvas
from sqlmodel import Session, select
from test_narrative_pages import _save_narrative_book
from test_story_pages import CONFIG, RULES, SOLUTIONS

from puzzlebook.compliance import book_disclosure, last_chatbot, record_published
from puzzlebook.content import record_cover_design
from puzzlebook.core.db import open_db
from puzzlebook.core.models import Book, ProvenanceEvent
from puzzlebook.core.scene import TAG_PROPS
from puzzlebook.core.scene.svg_art import SvgArtError, fill_seams, parse_art
from puzzlebook.design import DesignError, has_cover_design, interior_art, load_interior_art
from puzzlebook.export import CoverChoice, export_book
from puzzlebook.listing import ListingInputs
from puzzlebook.puzzles.base import REGISTRY
from puzzlebook.stage import EXPORT_CURRENT, EXPORT_STALE, book_stage

HEAD = '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 100 100">'
SQUARE = "M0 0 L40 0 C40 10 40 15 40 20 L0 20 Z"
PACK = "cruise.v3"
ENTRY = """[[asset]]
file = "{tag}.svg"
source = "test"
licence = "{licence}"
commercial_use = true
[[asset.part]]
name = "{tag}"
model = "Test Model"
model_licence = "{model_licence}"
seed = 1
prompt = "an object"
reference = "{tag}.png"
tracer = "test"
"""


def _svg(body: str = f'<path d="{SQUARE}" fill="#595959" transform="translate(10,30)"/>') -> str:
    return f"{HEAD}{body}</svg>"


def _opt_in(root: Path, slug: str = "cruise") -> Path:
    folder = root.parent / "assets" / "books" / slug / "interior"
    folder.mkdir(parents=True)
    (folder / "LICENCES.toml").write_text("", encoding="utf-8")
    return folder


def _pack_art(
    art_root: Path,
    tags: tuple[str, ...],
    *,
    svg: str | None = None,
    licence: str = "model-traced",
    model_licence: str = "Apache-2.0",
) -> Path:
    folder = art_root / PACK
    (folder / "reference").mkdir(parents=True)
    entries = []
    for tag in tags:
        (folder / f"{tag}.svg").write_text(svg or _svg(), encoding="utf-8")
        (folder / "reference" / f"{tag}.png").write_bytes(tag.encode())
        entries.append(ENTRY.format(tag=tag, licence=licence, model_licence=model_licence))
    (folder / "LICENCES.toml").write_text("".join(entries), encoding="utf-8")
    return folder


def _export_cruise(session, book, out: Path, root: Path):
    return export_book(
        session,
        book,
        CONFIG,
        REGISTRY["wordsearch"].content_spec,
        RULES,
        [],
        SOLUTIONS,
        CoverChoice(template="band", palette="navy", renderer="reportlab"),
        ListingInputs("Cruise", ["Mystery", "Ship"], []),
        out,
        root,
    )


def test_a_path_is_read_with_its_translate_and_fills_the_box_it_is_given():
    art = parse_art(_svg())
    assert (art.left, art.top, art.width, art.height) == (10, 30, 40, 20)
    assert art.aspect == 2 and art.shapes[0].gray == pytest.approx(0x59 / 255)

    buffer = BytesIO()
    canvas = Canvas(buffer, invariant=1, pageCompression=0)
    art.draw(canvas, 80, 80)  # the narrow side decides: scale 2, no distortion
    canvas.save()
    page = PdfReader(buffer).pages[0].get_contents().get_data().decode()
    assert "2 0 0 -2 -60 80 cm" in page
    assert "\nf\n" in page and "f*" not in page  # nonzero fill, SVG's rule
    # A line in the fill's own grey closes the seams, and the fill is drawn over it.
    assert "\n3 w\n" in page and "\n.34902 G\n" in page
    assert page.index("\nS\n") < page.index("\nf\n")


def test_only_paths_the_tracer_wrote_get_seam_lines_under_them_on_a_cover():
    traced = '<path d="M0 0 C1 0 2 1 2 2 Z " fill="#CEC6E8" transform="translate(10,30)"/>'
    drawn = (
        '<path d="M74 292 L74 128 Z" fill="#F2A541"/>'
        '<path d="M0 0 L5 5 Z" fill="#F2A541" transform="translate(3,4) scale(2)"/>'
    )
    line = ' stroke="#CEC6E8" stroke-width="3" stroke-linejoin="round"/>'
    lined = traced.removesuffix("/>") + line
    filled = fill_seams(f"{drawn}{traced}\n{traced}{drawn}")
    assert filled == f"{drawn}{lined}\n{lined}{traced}\n{traced}{drawn}"


@pytest.mark.parametrize(
    "body",
    [
        '<path d="M0 0 l5 5 Z" fill="#000000"/>',  # relative
        '<path d="M0 0 A1 1 0 0 1 5 5 Z" fill="#000000"/>',  # arc
        '<path d="M0 0 L5 5 9 9 Z" fill="#000000"/>',  # repeated without its letter
        '<path d="L5 5 Z" fill="#000000"/>',  # no M
        '<path d="M0 0 L5 5 Z L1 1" fill="#000000"/>',  # drawing after Z
        '<path d="M0 0 L5 ? Z" fill="#000000"/>',
        '<path d="M0 0 L5 5 Z"/>',  # no fill
        '<path d="M0 0 L5 5 Z" fill="#FF0000"/>',  # not a grey
        '<path d="M0 0 L5 5 Z" fill="#000000" stroke="#000000"/>',
        '<path d="M0 0 L5 5 Z" fill="#000000" transform="scale(2)"/>',
        '<g><path d="M0 0 L5 5 Z" fill="#000000"/></g>',
        '<rect width="5" height="5" fill="#000000"/>',
        '<path d="M0 0 L5 0 Z" fill="#000000"/>',  # no area
        "",
    ],
)
def test_anything_the_renderer_does_not_draw_is_refused(body):
    with pytest.raises(SvgArtError):
        parse_art(_svg(body))


def test_without_the_opt_in_file_a_book_gets_no_art(tmp_path):
    _pack_art(tmp_path / "art", ("rope",))
    assert load_interior_art(tmp_path, "cruise", PACK, {"rope"}, tmp_path / "art") is None


def test_used_art_replaces_its_prop_and_the_rest_is_listed_as_missing(tmp_path):
    _opt_in(tmp_path)
    folder = _pack_art(tmp_path / "art", ("rope", "key"))

    def load():
        tags = {"rope", "bottle", "plain"}
        return load_interior_art(tmp_path, "cruise", PACK, tags, tmp_path / "art")

    art = load()
    assert list(art.props) == ["rope"] and art.missing == ("bottle",)
    assert art.writer == "Test Model" and art.record == {
        "pack": PACK,
        "folder": "cruise",
        "hash": art.art_hash,
    }
    prop, drawn = art.props["rope"], TAG_PROPS["rope"]
    assert prop.name == drawn.name and prop.aspect == 2
    # No longer on its longest side than the code drawing it replaces.
    assert max(prop.sizes[1], prop.sizes[1] / prop.aspect) == pytest.approx(
        max(drawn.sizes[1], drawn.sizes[1] / drawn.aspect)
    )
    (folder / "reference" / "rope.png").write_bytes(b"changed")
    assert load().art_hash != art.art_hash


@pytest.mark.parametrize(
    ("kwargs", "message"),
    [
        ({"licence": "claude-drawn"}, "needs licence 'model-traced'"),
        ({"model_licence": "non-commercial"}, "model licence"),
        ({"svg": _svg('<path d="M0 0 L5 5 Z" fill="#123456"/>')}, "not in art_palette"),
        ({"svg": _svg('<path d="M0 0 h5 v5 z" fill="#000000"/>')}, "is not drawn"),
    ],
)
def test_art_that_fails_the_gate_stops_the_build_even_when_unused(tmp_path, kwargs, message):
    _opt_in(tmp_path)
    _pack_art(tmp_path / "art", ("rope",), **kwargs)
    with pytest.raises(DesignError, match=message):
        load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art")


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda folder: (folder / "LICENCES.toml").write_text(""), "no entry for the art file"),
        (lambda folder: (folder / "LICENCES.toml").unlink(), "Missing"),
        (lambda folder: (folder / "reference" / "rope.png").unlink(), "reference must be"),
        (lambda folder: (folder / "rope.svg").rename(folder / "lasso.svg"), "not named after"),
    ],
)
def test_a_missing_record_or_a_stray_file_stops_the_build(tmp_path, damage, message):
    _opt_in(tmp_path)
    damage(_pack_art(tmp_path / "art", ("rope",)))
    with pytest.raises(DesignError, match=message):
        load_interior_art(tmp_path, "cruise", PACK, {"rope"}, tmp_path / "art")


def test_interior_art_may_not_hold_a_whole_composition(tmp_path):
    _opt_in(tmp_path)
    folder = _pack_art(tmp_path / "art", ("rope",))
    licences = folder / "LICENCES.toml"
    part_key = """scope = "composition"
"""
    licences.write_text(licences.read_text(encoding="utf-8") + part_key, encoding="utf-8")
    with pytest.raises(DesignError, match="may not hold a model composition"):
        load_interior_art(tmp_path, "cruise", PACK, {"rope"}, tmp_path / "art")


def test_a_plain_book_is_refused(tmp_path):
    _opt_in(tmp_path)
    with pytest.raises(DesignError, match="needs a story book"):
        load_interior_art(tmp_path, "cruise", None, set())


def _case_art(folder: Path, numbers: tuple[int, ...], **changes) -> Path:
    """Case pictures with their entries and references in a book's interior folder."""
    (folder / "reference").mkdir(exist_ok=True)
    fields = {"licence": "model-traced", "model_licence": "Apache-2.0"} | changes
    entries = []
    for number in numbers:
        name = f"case-{number}"
        (folder / f"{name}.svg").write_text(_svg(), encoding="utf-8")
        (folder / "reference" / f"{name}.png").write_bytes(name.encode())
        entries.append(ENTRY.format(tag=name, **fields))
    (folder / "LICENCES.toml").write_text("".join(entries), encoding="utf-8")
    return folder


def test_case_pictures_are_loaded_recorded_and_hashed_without_any_tag_art(tmp_path):
    folder = _case_art(_opt_in(tmp_path), (2,))
    (folder / "desktop.ini").write_bytes(b"")

    def load():
        return load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art", [1, 2])

    art = load()
    assert list(art.cases) == [2] and art.missing_cases == (1,) and art.props == {}
    assert art.record == {"pack": PACK, "folder": "cruise", "hash": art.art_hash}
    assert art.writer == "Test Model" and "case-2.svg" in art.licences[0]
    assert "No picture on the opening of mystery: 1" in art.report()
    (folder / "reference" / "case-2.png").write_bytes(b"changed")
    assert load().art_hash != art.art_hash


def test_a_book_without_case_pictures_keeps_the_hash_it_had(tmp_path):
    _opt_in(tmp_path)
    _pack_art(tmp_path / "art", ("rope",))

    def load(cases):
        return load_interior_art(tmp_path, "cruise", PACK, {"rope"}, tmp_path / "art", cases)

    assert load([]).art_hash == load([1, 2]).art_hash


@pytest.mark.parametrize(
    ("damage", "message"),
    [
        (lambda folder: (folder / "LICENCES.toml").write_text(""), "no entry for the art file"),
        (lambda folder: (folder / "reference" / "case-1.png").unlink(), "reference must be"),
        (
            lambda folder: _case_art(folder, (1,), licence="claude-drawn"),
            "model-traced",
        ),
        (
            lambda folder: (folder / "case-1.svg").write_text(
                _svg('<path d="M0 0 L5 5 Z" fill="#123456"/>')
            ),
            "not in art_palette",
        ),
        (lambda folder: (folder / "case-1.svg").rename(folder / "case-3.svg"), "no opening page"),
        (lambda folder: (folder / "case-1.svg").rename(folder / "case-01.svg"), "does not belong"),
        (lambda folder: (folder / "finale.svg").write_text(_svg()), "does not belong"),
        (lambda folder: (folder / "case-2.png").write_bytes(b""), "does not belong"),
    ],
)
def test_a_case_picture_that_fails_the_gate_or_a_stray_file_stops_the_build(
    tmp_path, damage, message
):
    damage(_case_art(_opt_in(tmp_path), (1,)))
    with pytest.raises(DesignError, match=message):
        load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art", [1, 2])


def test_export_draws_case_pictures_records_them_and_status_follows(tmp_path, monkeypatch):
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "no-pack-art")
    engine = open_db(_save_narrative_book(tmp_path))
    folder = _opt_in(tmp_path)
    out = tmp_path / "out"
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()

        def stage():
            return book_stage(session, book, CONFIG, SOLUTIONS, out, tmp_path)

        _export_cruise(session, book, tmp_path / "plain", tmp_path)
        assert not book_disclosure(session, book.id)["images"].ai_generated
        _export_cruise(session, book, out, tmp_path)
        assert stage().export == EXPORT_CURRENT

        _case_art(folder, (1,))
        assert stage().export == EXPORT_STALE
        assert stage().case_pictures == "0 of 2 phrases saved, 1 drawn"
        result = _export_cruise(session, book, out, tmp_path)
        assert stage().export == EXPORT_CURRENT
        assert book_disclosure(session, book.id)["images"].ai_generated
    engine.dispose()
    record = json.loads((out / "book.json").read_text(encoding="utf-8"))["interior_art"]
    assert record["hash"] == result.interior_art.art_hash

    plain = PdfReader(tmp_path / "plain" / "interior.pdf").pages
    drawn = PdfReader(out / "interior.pdf").pages
    changed = [
        number
        for number, (before, after) in enumerate(zip(plain, drawn, strict=True))
        if before.get_contents().get_data() != after.get_contents().get_data()
    ]
    # Only the first opening page differs.
    assert len(changed) == 1 and "How It Began" in drawn[changed[0]].extract_text()


def test_a_folder_holding_only_interior_art_is_not_a_cover_design(tmp_path):
    _opt_in(tmp_path)
    folder = tmp_path.parent / "assets" / "books" / "cruise"
    assert not has_cover_design(folder)
    (folder / "design.toml").write_text("", encoding="utf-8")
    assert has_cover_design(folder)


def test_export_records_used_art_once_and_a_book_without_the_opt_in_is_unchanged(
    tmp_path, monkeypatch
):
    _pack_art(tmp_path / "art", ("rope", "tool", "trophy"))
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "art")
    engine = open_db(_save_narrative_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()

        def export(name: str):
            out = tmp_path / name
            result = _export_cruise(session, book, out, tmp_path)
            return result, out, json.loads((out / "book.json").read_text(encoding="utf-8"))

        _, plain, plain_record = export("plain")
        assert plain_record["interior_art"] is None
        assert not book_disclosure(session, book.id)["images"].ai_generated

        _opt_in(tmp_path)
        result, traced, record = export("traced")
        export("again")
        answer = book_disclosure(session, book.id)["images"]
        events = session.exec(
            select(ProvenanceEvent).where(ProvenanceEvent.model == "Test Model")
        ).all()
    engine.dispose()
    assert answer.ai_generated and len(answer.evidence) == 1 and len(events) == 1
    assert events[0].source == "llm"
    assert record["interior_art"]["hash"] == result.interior_art.art_hash
    assert str(tmp_path) not in json.dumps(record)
    assert "images: YES" in (traced / "disclosure.md").read_text(encoding="utf-8")
    assert (traced / "interior.pdf").read_bytes() != (plain / "interior.pdf").read_bytes()
    assert (traced / "interior.pdf").read_bytes() == (
        tmp_path / "again" / "interior.pdf"
    ).read_bytes()


def test_the_tracer_picks_greys_by_lightness_from_the_same_palette_as_the_build():
    source = Path(__file__).parents[1] / "tools" / "image_art" / "greys.py"
    spec = importlib.util.spec_from_file_location("image_art_greys", source)
    greys = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(greys)
    assert tuple(greys.GREYS) == interior_art.GREYS
    assert greys.nearest_grey(0, 0, 255) == "#595959"  # blue is dark, whatever its hue
    assert greys.nearest_grey(255, 255, 0) == "#FFFFFF"  # yellow is nearly white
    assert greys.nearest_grey(150, 150, 150) == "#949494"
    assert greys.is_key_green(20, 200, 60) and greys.is_key_green(120, 230, 150)
    assert not greys.is_key_green(148, 148, 148) and not greys.is_key_green(60, 80, 60)


def test_status_calls_an_export_stale_when_the_interior_art_differs(tmp_path, monkeypatch):
    pack_folder = _pack_art(tmp_path / "art", ("rope", "tool", "trophy"))
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "art")
    engine = open_db(_save_narrative_book(tmp_path))
    out = tmp_path / "out"
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()

        def export():
            _export_cruise(session, book, out, tmp_path)

        def stage():
            return book_stage(session, book, CONFIG, SOLUTIONS, out, tmp_path)

        def state() -> str:
            return stage().export

        export()
        # A book.json written before ADR 0024 has no entry, and the book has not opted in.
        saved = json.loads((out / "book.json").read_text(encoding="utf-8"))
        del saved["interior_art"]
        (out / "book.json").write_text(json.dumps(saved), encoding="utf-8")
        assert state() == EXPORT_CURRENT
        opt_in = _opt_in(tmp_path)
        assert state() == EXPORT_STALE
        export()
        assert state() == EXPORT_CURRENT
        (pack_folder / "reference" / "rope.png").write_bytes(b"changed")
        assert state() == EXPORT_STALE
        export()
        (pack_folder / "LICENCES.toml").write_text("asset = [", encoding="utf-8")
        # Art that no longer loads cannot match the export, and `status` says which file to fix.
        broken = stage()
        assert broken.export == EXPORT_STALE and broken.name == "interior art unusable"
        assert str(pack_folder / "LICENCES.toml") in broken.next_step
        assert "\n" not in broken.next_step
        record_published(
            session, book, "paperback", datetime.now(UTC).date(), None, CONFIG.kdp.quota
        )
        published = stage()
        assert published.name == "published" and published.export == EXPORT_STALE
        assert str(pack_folder / "LICENCES.toml") in published.next_step
        (opt_in / "LICENCES.toml").unlink()
        assert state() == EXPORT_STALE  # all six files exist, so not "none yet"
    engine.dispose()


@pytest.mark.parametrize("model", ['"  "', r'"Test\nModel"', r'"Test Model\n"'])
def test_a_blank_or_multi_line_model_name_stops_the_load(tmp_path, model):
    _opt_in(tmp_path)
    folder = _pack_art(tmp_path / "art", ("rope",))
    licences = folder / "LICENCES.toml"
    text = licences.read_text(encoding="utf-8").replace('"Test Model"', model)
    licences.write_text(text, encoding="utf-8")
    with pytest.raises(DesignError, match=r"(?s)LICENCES\.toml.*model"):
        load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art")


@pytest.mark.parametrize("value", ["1", "true", "2026-11-28"])
def test_an_asset_that_is_not_a_list_is_a_design_error(tmp_path, value):
    folder = _opt_in(tmp_path)
    (folder / "LICENCES.toml").write_text(f"asset = {value}\n", encoding="utf-8")
    with pytest.raises(DesignError, match="asset"):
        load_interior_art(tmp_path, "cruise", PACK, set())


@pytest.mark.parametrize(
    ("text", "message"),
    [("asset = [", "is not valid TOML"), ("", "has no entry for the art file")],
)
def test_a_licence_file_error_says_which_file(tmp_path, text, message):
    _opt_in(tmp_path)
    licences = _pack_art(tmp_path / "art", ("rope",)) / "LICENCES.toml"
    licences.write_text(text, encoding="utf-8")
    with pytest.raises(DesignError, match=message) as caught:
        load_interior_art(tmp_path, "cruise", PACK, set(), tmp_path / "art")
    assert str(licences) in str(caught.value)


@pytest.mark.parametrize("name", ["desktop.ini", "Thumbs.db", ".DS_Store"])
def test_an_operating_system_file_does_not_make_a_cover_design(tmp_path, name):
    _opt_in(tmp_path)
    folder = tmp_path.parent / "assets" / "books" / "cruise"
    (folder / name).write_bytes(b"")
    assert not has_cover_design(folder)
    (folder / "art.svg").write_text(_svg(), encoding="utf-8")  # a cover file, no design.toml
    assert has_cover_design(folder)


def test_every_image_model_name_reaches_the_provenance_log_in_full(tmp_path, monkeypatch):
    folder = _pack_art(tmp_path / "art", ("rope", "tool"))
    monkeypatch.setattr(interior_art, "INTERIOR_ART_DIR", tmp_path / "art")
    names = ("A First Long Image Model Name 4B", "B Second Long Image Model Name 9B")
    licences = folder / "LICENCES.toml"
    text = licences.read_text(encoding="utf-8")
    for name in names:
        text = text.replace('"Test Model"', f'"{name}"', 1)
    licences.write_text(text, encoding="utf-8")
    _opt_in(tmp_path)
    engine = open_db(_save_narrative_book(tmp_path))
    with Session(engine) as session:
        book = session.exec(select(Book).where(Book.slug == "cruise")).one()
        record_cover_design(session, book, "pop", 1, "0" * 64, "claude", "Cover Writer")
        _export_cruise(session, book, tmp_path / "out", tmp_path)
        # The web forms' pre-fill keeps the cover writer; an image model never lands in it.
        assert last_chatbot(session) == "Cover Writer"
    engine.dispose()
    log = json.loads((tmp_path / "out" / "provenance.json").read_text(encoding="utf-8"))
    models = [event["model"] for event in log["events"] if event["item_kind"] == "interior_art"]
    assert models == [", ".join(names)]


@pytest.fixture
def tmp_path(tmp_path):
    """A scratch book folder. Its parent holds `assets/`, as in the project (ADR 0008)."""
    book = tmp_path / "book"
    book.mkdir()
    return book
