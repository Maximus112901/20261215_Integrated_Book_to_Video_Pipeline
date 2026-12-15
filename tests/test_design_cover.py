"""HTML cover renderer (ADR 0015, slice C1). The Edge tests need Edge and skip without it."""

import re
import subprocess
import tempfile
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

import pytest
from pypdf import PdfReader
from sqlmodel import Session, select

from puzzlebook.cli import main
from puzzlebook.config import Config, load_config
from puzzlebook.content import record_cover_design
from puzzlebook.core.books import create_book
from puzzlebook.core.cover import cover_geometry
from puzzlebook.core.db import open_db
from puzzlebook.core.models import BookSpec, ContentItem, PuzzleContent
from puzzlebook.design import EdgeError, load_template, render_html_cover, template_ids
from puzzlebook.design.edge import EDGE_PATHS, find_edge, print_to_pdf
from tests.demo_words import word_lists

PAGES = 100
needs_edge = pytest.mark.skipif(
    not any(path.is_file() for path in EDGE_PATHS), reason="Microsoft Edge is not installed"
)


def _book() -> BookSpec:
    return BookSpec(
        title="Cozy Murder Mystery Word Search",
        author="Test Author",
        seed=5,
        page_count=PAGES,
        params={"size": 13},
        puzzles=[
            PuzzleContent(subtheme=f"Set {number}", words=words)
            for number, words in enumerate(word_lists(3), start=1)
        ],
    )


@pytest.fixture(scope="module")
def cover(tmp_path_factory):
    path = tmp_path_factory.mktemp("html_cover") / "cover.pdf"
    build = render_html_cover(_book(), load_config(), "band", "navy", "A Subtitle", path)
    return build, PdfReader(path)


@needs_edge
def test_cover_is_one_page_at_the_exact_kdp_size(cover):
    build, reader = cover
    geometry = cover_geometry(load_config(), PAGES)
    assert len(reader.pages) == 1
    for box in (reader.pages[0].mediabox, reader.pages[0].trimbox):
        assert float(box.width) == pytest.approx(geometry.width, abs=0.01)
        assert float(box.height) == pytest.approx(geometry.height, abs=0.01)
    assert build.edge_version != ""


@needs_edge
def test_every_font_is_embedded_and_the_text_is_real(cover):
    _, reader = cover
    fonts = reader.pages[0]["/Resources"]["/Font"].values()
    assert fonts
    for font in fonts:
        font = font.get_object()
        descriptor = font.get("/FontDescriptor")
        if descriptor is None:  # composite font: the descriptor sits on the descendant
            descriptor = font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
        assert any(key in descriptor.get_object() for key in ("/FontFile2", "/FontFile3"))
    text = reader.pages[0].extract_text()
    assert "Cozy Murder" in text and "Test Author" in text and "A Subtitle" in text


@needs_edge
def test_nothing_is_drawn_in_the_barcode_half_of_the_back(cover):
    _, reader = cover
    config = load_config()
    geometry = cover_geometry(config, PAGES)
    limit = geometry.back.y + geometry.back.height / 2 + config.kdp.cover.barcode_margin_in * 72
    page = reader.pages[0]
    low_text = []

    def visit(text, cm, text_matrix, _font, _size):
        # Edge draws text inside a flipped, scaled matrix, so the true position is cm x tm,
        # measured from the cropped page's own corner.
        x_position = cm[0] * text_matrix[4] + cm[4] - float(page.mediabox.left)
        y_position = cm[3] * text_matrix[5] + cm[5] - float(page.mediabox.bottom)
        in_back = geometry.back.x <= x_position <= geometry.back.x + geometry.back.width
        if text.strip() and in_back and y_position < limit:
            low_text.append(text)

    page.extract_text(visitor_text=visit)
    assert low_text == []
    assert "3 word search puzzles" in page.extract_text()  # the back text exists, above the half


class _Probe(BaseHTTPRequestHandler):
    def do_GET(self):
        self.server.hits.append(self.path)
        self.send_response(404)
        self.end_headers()

    def log_message(self, *_args):
        pass


@needs_edge
def test_a_template_cannot_reach_the_network(tmp_path):
    server = HTTPServer(("127.0.0.1", 0), _Probe)
    server.hits = []
    threading.Thread(target=server.serve_forever, daemon=True).start()
    page = tmp_path / "probe.html"
    page.write_text(f'<img src="http://probe.test:{server.server_port}/x.png">', encoding="utf-8")
    executable = find_edge(load_config())
    try:
        # Control: the same page with the block lifted does reach the server, so zero hits below
        # means the block works and not that the page never asked.
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as profile:
            subprocess.run(
                [
                    str(executable),
                    "--headless=new",
                    "--edge-skip-compat-layer-relaunch",  # as print_to_pdf: wait for Edge
                    "--disable-gpu",
                    "--host-resolver-rules=MAP probe.test 127.0.0.1",
                    f"--user-data-dir={profile}",
                    f"--print-to-pdf={tmp_path / 'control.pdf'}",
                    page.as_uri(),
                ],
                capture_output=True,
                timeout=90,
                check=False,
            )
        assert server.hits, "the control run made no request, so this test proves nothing"
        server.hits.clear()
        print_to_pdf(executable, page, tmp_path / "blocked.pdf")
        assert server.hits == []
    finally:
        server.shutdown()


def test_no_template_names_an_outside_url():
    # file:/// URLs come in as variables; a literal http, https or // in a template would not.
    pattern = re.compile(r"https?:|(?<![:/])//")
    for template_id in template_ids():
        source = (load_template(template_id).folder / "cover.html.j2").read_text(encoding="utf-8")
        assert pattern.search(source) is None, template_id


def test_template_metadata_and_hash():
    template = load_template("band")
    assert (template.metadata.id, template.metadata.origin) == ("band", "claude")
    assert load_template("band").template_hash == template.template_hash
    with pytest.raises(ValueError, match="Unknown HTML cover template"):
        load_template("../band")


def test_missing_edge_stops_with_a_clear_message(tmp_path):
    base = load_config().model_dump()
    base["design"] = {"browser_path": str(tmp_path / "no-such-msedge.exe")}
    with pytest.raises(EdgeError, match="browser_path"):
        find_edge(Config.model_validate(base))


def test_unknown_palette_is_refused_before_edge_runs(tmp_path):
    with pytest.raises(ValueError, match="palette"):
        render_html_cover(_book(), load_config(), "band", "neon", None, tmp_path / "x.pdf")


def _session_and_book(tmp_path):
    config = load_config()
    session = Session(open_db(tmp_path / "test.db"))
    book = create_book(
        session,
        config,
        slug="camp",
        title="T",
        author="A",
        theme="Camping",
        seed=1,
        puzzles=16,
        solutions_per_page=4,
        grid_size=15,
        min_grid_size=4,
    )
    return session, book


def test_a_claude_template_is_recorded_once_as_an_llm_image(tmp_path):
    from puzzlebook.compliance import book_disclosure

    session, book = _session_and_book(tmp_path)
    with session:
        assert book_disclosure(session, book.id)["images"].ai_generated is False
        args = (session, book, "band", 1, "abc", "claude", "Claude Code (claude-sonnet-5-5)")
        assert record_cover_design(*args) is True
        assert record_cover_design(*args) is False  # a rebuild adds nothing
        answer = book_disclosure(session, book.id)["images"]
        assert answer.ai_generated is True and "first draft: llm" in answer.evidence[0]
        assert book_disclosure(session, book.id)["text"].ai_generated is False
        items = session.exec(select(ContentItem).where(ContentItem.kind == "cover")).all()
        assert [item.category for item in items] == ["images"]


def test_an_owner_template_records_nothing_and_a_bad_writer_name_is_refused(tmp_path):
    session, book = _session_and_book(tmp_path)
    with session:
        assert record_cover_design(session, book, "mine", 1, "abc", "owner", "Me") is False
        with pytest.raises(ValueError, match="chatbot name"):
            record_cover_design(session, book, "band", 1, "abc", "claude", "  ")
        assert session.exec(select(ContentItem)).all() == []


@needs_edge
def test_cli_builds_the_cover_and_reports_images_yes(tmp_path, capsys):
    db = str(tmp_path / "test.db")
    new_book = ["--db", db, "new-book", "--slug", "camp", "--title", "T", "--author", "A"]
    assert main([*new_book, "--theme", "Camping", "--seed", "1", "--puzzles", "16"]) == 0
    words = ",".join(word_lists(1)[0])
    main(["--db", db, "type-list", "--book", "camp", "--subtheme", "Set", "--words", words])
    capsys.readouterr()
    command = ["--db", db, "html-cover", "--book", "camp", "--template", "band"]
    assert (
        main([*command, "--chatbot", "Claude Code (claude-sonnet-5-5)", "--out", str(tmp_path)])
        == 0
    )
    assert "images = YES" in capsys.readouterr().out
    assert len(PdfReader(Path(tmp_path) / "cover.pdf").pages) == 1
    main(["--db", db, "disclosure", "--book", "camp"])
    assert "images: YES" in capsys.readouterr().out
