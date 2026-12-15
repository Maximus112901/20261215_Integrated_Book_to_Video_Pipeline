import pytest
from pypdf import PdfReader

import puzzlebook.puzzles  # noqa: F401  (registers the plugin)
from puzzlebook.cli import main
from puzzlebook.config import load_config
from puzzlebook.core.build import build_interior
from puzzlebook.core.layout import max_puzzles
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.puzzles.base import REGISTRY
from tests.demo_words import word_lists

PAGES = 24


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    config = load_config()
    count = max_puzzles(PAGES, REGISTRY["wordsearch"].solutions_per_page)
    book = BookSpec(
        title="Test Book",
        author="Test Author",
        seed=3,
        page_count=PAGES,
        params={"size": 15, "difficulty": "medium"},
        puzzles=[
            PuzzleContent(subtheme=f"Set {index}", words=words)
            for index, words in enumerate(word_lists(count), start=1)
        ],
    )
    folder = tmp_path_factory.mktemp("books")
    first = build_interior(book, config, folder / "first.pdf")
    second = build_interior(book, config, folder / "second.pdf")
    return first, second


def test_page_count_and_size_match_trim_plus_bleed(built):
    reader = PdfReader(built[0])
    assert len(reader.pages) == PAGES
    for page in reader.pages:
        assert float(page.mediabox.width) / 72 == pytest.approx(6.125)
        assert float(page.mediabox.height) / 72 == pytest.approx(9.25)


def test_every_font_is_embedded(built):
    reader = PdfReader(built[0])
    seen = 0
    for page in reader.pages:
        for font in page["/Resources"]["/Font"].values():
            font = font.get_object()
            descriptor = font.get("/FontDescriptor")
            if descriptor is None:  # composite font: the descriptor sits on the descendant
                descriptor = font["/DescendantFonts"][0].get_object()["/FontDescriptor"]
            assert any(
                key in descriptor.get_object() for key in ("/FontFile", "/FontFile2", "/FontFile3")
            )
            seen += 1
    assert seen > 0


def test_no_text_is_smaller_than_the_kdp_minimum(built):
    minimum = load_config().kdp.fonts.min_pt
    sizes = set()

    def visit(text, current_matrix, text_matrix, font_dict, font_size):
        if text.strip():
            sizes.add(font_size * abs(text_matrix[0]))

    for page in PdfReader(built[0]).pages:
        page.extract_text(visitor_text=visit)
    assert sizes
    assert min(sizes) >= minimum


def test_same_book_gives_byte_identical_pdfs(built):
    assert built[0].read_bytes() == built[1].read_bytes()


def test_cli_builds_from_saved_lists(tmp_path, capsys):
    db = str(tmp_path / "test.db")
    new_book = ["--db", db, "new-book", "--slug", "camp", "--title", "T", "--author", "A"]
    assert main([*new_book, "--theme", "Camping", "--seed", "1", "--puzzles", "16"]) == 0
    for number, words in enumerate(word_lists(3), start=1):
        saved = main(
            ["--db", db, "type-list", "--book", "camp", "--subtheme", f"Set {number}"]
            + ["--words", ",".join(words)]
        )
        assert saved == 0
    assert main(["--db", db, "build", "--book", "camp", "--out", str(tmp_path)]) == 0
    assert len(PdfReader(tmp_path / "interior.pdf").pages) == 24


def test_cli_refuses_a_book_with_no_lists(tmp_path, capsys):
    db = str(tmp_path / "test.db")
    main(
        ["--db", db, "new-book", "--slug", "empty", "--title", "T", "--author", "A"]
        + ["--theme", "X", "--seed", "1"]
    )
    assert main(["--db", db, "build", "--book", "empty", "--out", str(tmp_path)]) == 1
    assert "no saved word lists" in capsys.readouterr().err
