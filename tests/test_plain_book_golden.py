"""A plain word search interior must not change when story or styling code changes.

`test_same_book_gives_byte_identical_pdfs` only compares two builds from one run, so it cannot
notice a change that alters every build the same way. This pins the bytes of one fixed book.
"""

import hashlib

import puzzlebook.puzzles  # noqa: F401  (registers the plugin)
from puzzlebook.config import load_config
from puzzlebook.core.build import build_interior
from puzzlebook.core.layout import max_puzzles
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.puzzles.base import REGISTRY
from tests.demo_words import word_lists

PAGES = 24
# If this fails after a change meant for story books only, the change leaked into plain books:
# fix the change. Update the hash only when plain books are meant to look different (a layout or
# puzzle change, or a ReportLab upgrade), and say so in the commit message.
PLAIN_BOOK_SHA256 = "e26ebfacb16f17297538e8dd90bc06d957b250bf97294f9516f0bb625c8588db"


def test_plain_book_interior_bytes_are_unchanged(tmp_path):
    count = max_puzzles(PAGES, REGISTRY["wordsearch"].solutions_per_page)
    book = BookSpec(
        title="Plain",
        author="A",
        seed=3,
        page_count=PAGES,
        params={"size": 15, "difficulty": "medium"},
        puzzles=[
            PuzzleContent(subtheme=f"Set {index}", words=words)
            for index, words in enumerate(word_lists(count), start=1)
        ],
    )
    path = build_interior(book, load_config(), tmp_path / "plain.pdf")
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PLAIN_BOOK_SHA256
