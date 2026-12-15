"""Import of a format 6 folder: held cases, frozen files and `--sync` (ADR 0005)."""

import hashlib
import json
from pathlib import Path

import pytest
from pack_contract.errors import PackError
from pack_contract.pack_fields import current_path
from pack_fixtures import PACKS  # noqa: F401  (puts the contract's test builders on the path)

from kdp_longform.adapters.filesystem_book import FilesystemBookStore, FilesystemPackSource
from kdp_longform.application.import_book import import_book

from pack_data import SIZES, case_pack, text_of  # isort: skip


def _entries(node):
    """Every file the pack names: an object with a path and a sha256."""
    if isinstance(node, dict):
        if "path" in node and "sha256" in node:
            yield node
        for value in node.values():
            yield from _entries(value)
    elif isinstance(node, list):
        for value in node:
            yield from _entries(value)


def make_factory(tmp_path: Path, fresh: tuple[int, ...], frozen: tuple[int, ...]) -> Path:
    """A factory folder. Each case names pictures of its own, so a changed picture of a frozen
    case is not a file of a new case. Their bytes are the file names."""
    root = tmp_path / "factory"
    folder = root / "book" / "out" / "story_fixture" / "video_pack"
    folder.mkdir(parents=True)
    for number in (*fresh, *frozen):
        data = case_pack(number)
        if number in frozen:
            data["format_version"] = 5
            data["export"]["interior_sha256"] = "0" * 64
        for entry in data["assets"]["case_art"]:
            entry["path"] = f"assets/books/story_fixture/interior/case-{number}.svg"
            entry["png"]["path"] = f"out/story_fixture/video_pack/case-{number:03}.png"
        for entry in data["assets"]["backgrounds"]:
            entry["path"] = f"assets/books/story_fixture/video/background-{number}.svg"
            entry["png"]["path"] = f"out/story_fixture/video_pack/case-{number:03}-background.png"
        for entry in _entries(data["assets"]):
            for key in ("path", "licence"):
                if entry.get(key):
                    target = root / current_path(entry[key])
                    target.parent.mkdir(parents=True, exist_ok=True)
                    if not target.exists():
                        target.write_bytes(entry[key].encode())
            entry["sha256"] = hashlib.sha256(
                (root / current_path(entry["path"])).read_bytes()
            ).hexdigest()
        (folder / f"case-{number:03}.json").write_text(text_of(data), encoding="utf-8")
    index = {"format_version": 6, "held_cases": sorted(frozen)}
    (folder / "index.json").write_text(text_of(index), encoding="utf-8")
    return folder


def run_import(folder, books, **options):
    return import_book(
        FilesystemPackSource(folder),
        FilesystemBookStore(books),
        video_grid_sizes=SIZES,
        **options,
    )


def test_a_frozen_case_is_imported_beside_new_ones(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    result = run_import(folder, tmp_path / "books")
    assert result.book.held_cases == (1,) and result.book.filmed == (1, 2, 3)
    assert "video_pack/index.json" in result.files
    assert result.warnings == ()


def test_a_file_that_only_a_frozen_case_names_may_change_in_the_factory(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    books = tmp_path / "books"
    run_import(folder, books)
    picture = (
        tmp_path / "factory" / "assets" / "books" / "story_fixture" / "interior" / "case-1.svg"
    )
    picture.write_bytes(b"redrawn")

    # No asset copy is stored any more (ADR 0008), so nothing is kept for the frozen case.
    result = run_import(folder, books, only_if_changed=True)
    assert any("no copy is kept" in warning for warning in result.warnings)
    assert not (books / "story_fixture" / "assets").exists()


def test_a_changed_file_of_a_frozen_case_with_no_earlier_copy_is_a_warning(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    (
        tmp_path / "factory" / "assets" / "books" / "story_fixture" / "interior" / "case-1.svg"
    ).write_bytes(b"redrawn")
    result = run_import(folder, tmp_path / "books")
    assert any("no copy is kept" in warning for warning in result.warnings)


def test_a_changed_file_of_a_new_case_is_still_an_error(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    (
        tmp_path / "factory" / "assets" / "books" / "story_fixture" / "interior" / "case-2.svg"
    ).write_bytes(b"redrawn")
    with pytest.raises(PackError, match="sha256"):
        run_import(folder, tmp_path / "books")


def test_sync_changes_nothing_on_a_second_run(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    books = tmp_path / "books"
    first = run_import(folder, books, only_if_changed=True)
    assert first.changed
    stored = books / "story_fixture"
    before = {path: path.stat().st_mtime_ns for path in stored.rglob("*") if path.is_file()}

    second = run_import(folder, books, only_if_changed=True)
    assert not second.changed
    assert {path: path.stat().st_mtime_ns for path in stored.rglob("*") if path.is_file()} == before


def test_sync_replaces_the_book_when_a_pack_changed(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    books = tmp_path / "books"
    run_import(folder, books, only_if_changed=True)
    pack = folder / "case-002.json"
    data = json.loads(pack.read_text(encoding="utf-8"))
    data["case"]["notes"]["setting"] = "A new setting"
    pack.write_text(text_of(data), encoding="utf-8")
    assert run_import(folder, books, only_if_changed=True).changed


def test_a_book_already_imported_needs_force_without_sync(tmp_path):
    folder = make_factory(tmp_path, fresh=(2, 3), frozen=(1,))
    books = tmp_path / "books"
    run_import(folder, books)
    with pytest.raises(PackError, match="--force"):
        run_import(folder, books)
