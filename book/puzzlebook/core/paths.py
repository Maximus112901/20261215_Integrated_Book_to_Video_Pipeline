"""Where the shared assets live (ADR 0008).

The book folder sits inside the repository, and `assets/` sits beside it. A `root` argument in this
project is the book folder (database, config, `out/`). The assets come from the folder above it.
Tests give a scratch book folder, so the assets of a test live in that folder's parent.
"""

from pathlib import Path

BOOK_ROOT = Path(__file__).resolve().parent.parent.parent
REPO_ROOT = BOOK_ROOT.parent
ASSETS_DIR = REPO_ROOT / "assets"


def repo_root(root: Path) -> Path:
    """The project root that pack paths are relative to, from the book folder."""
    return root.parent


def assets_dir(root: Path) -> Path:
    return repo_root(root) / "assets"


def book_assets(root: Path, slug: str) -> Path:
    """`assets/books/<slug>/`: a book's design, cover art, scenes, companion and video art."""
    return assets_dir(root) / "books" / slug
