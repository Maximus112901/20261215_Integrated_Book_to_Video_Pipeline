"""Builds a synthetic book folder with art, for the art tests. No real data (CLAUDE.md, tests)."""

import hashlib
import json
import shutil
from pathlib import Path

from pack_contract.book import Book
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "tests" / "fixtures" / "art"
PACK = PACKS / "story_v2.video_pack.json"
SLUG = "synthetic-case"


def sha256_of(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def make_art_book(tmp_path: Path) -> tuple[Path, Book]:
    """A copy of the art fixtures in the scratch repository (the parent of the video folder), and
    the pack that names them with their real hashes. Returns that folder and the parsed book."""
    folder = tmp_path.parent
    shutil.copytree(ART, folder, dirs_exist_ok=True)
    pack = json.loads(PACK.read_text(encoding="utf-8"))
    assets = pack["assets"]
    assets["case_art"][0]["sha256"] = sha256_of(folder / "assets" / "case-1.svg")
    assets["cover_art"]["sha256"] = sha256_of(folder / "assets" / "cover.svg")
    assets["cover_pdf"]["sha256"] = sha256_of(folder / "book" / "out" / SLUG / "cover.pdf")
    text = json.dumps(pack)
    stored = tmp_path / "input" / "books" / SLUG  # the imported pack; its assets are read in place
    stored.mkdir(parents=True)
    (stored / "video_pack.json").write_text(text, encoding="utf-8")
    book = parse_pack(text, video_grid_sizes=frozenset({12, 13, 15, 17}))
    return folder, book
