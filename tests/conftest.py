from pathlib import Path

import pytest

from kdp_longform.application.pack_parser import parse_pack
from kdp_longform.infrastructure.config import load_theme, load_video_settings

ROOT = Path(__file__).resolve().parents[1]
FONT_FOLDER = ROOT / "input" / "fonts"


@pytest.fixture(scope="session")
def settings():
    return load_video_settings(ROOT / "config" / "video.toml")


@pytest.fixture(scope="session")
def theme():
    return load_theme(ROOT / "config" / "themes" / "cozy_mystery.toml")


@pytest.fixture(scope="session")
def book():
    pack = ROOT / "tests" / "fixtures" / "video_pack" / "quiz_book_v2.video_pack.json"
    return parse_pack(
        pack.read_text(encoding="utf-8"), video_grid_sizes=frozenset({12, 13, 15, 17})
    )


@pytest.fixture(scope="session")
def font_folder():
    """The licensed font files are git-ignored, so a clean checkout skips the drawing tests."""
    needed = ("AtkinsonHyperlegible-Bold.ttf", "InterDisplay-Black.ttf")
    if not all((FONT_FOLDER / name).is_file() for name in needed):
        pytest.skip("input/fonts has no font files")
    return FONT_FOLDER
