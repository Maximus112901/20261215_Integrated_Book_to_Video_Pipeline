"""Format 3: one pack for each video case (ADR 0017). The fixtures are the factory's own."""

import copy
import hashlib
import json
import shutil
from pathlib import Path

import pytest
from pack_contract.book_files import parse_book_files
from pack_contract.errors import PackError
from pack_contract.pack_fields import current_path
from pack_contract.pack_parser import parse_pack
from pack_fixtures import PACKS

from kdp_longform.adapters.filesystem_book import FilesystemBookStore, FilesystemPackSource
from kdp_longform.application.case_round import find_mystery
from kdp_longform.application.case_theme import BookTheme, theme_for_book
from kdp_longform.application.case_variety import book_checks, book_only_count
from kdp_longform.application.import_book import import_book
from kdp_longform.application.upload_text import UploadSettings
from kdp_longform.domain.art import ArtImage, ArtSet
from kdp_longform.main import load_imported_book, main

FOLDER = PACKS
SMALL = FOLDER / "small_v3.video_pack.json"
STORY = FOLDER / "story_v3.video_pack.json"
# Byte copies of the factory's fixtures `small.video_pack.json` and `story.video_pack.json`.
PINNED_SHA256 = {
    SMALL: "bba837024c529109fab0f7394711ff28489a4b73cd40fe2715f4bbaa0de9e331",
    STORY: "1c38682ef0be7f419b6403e43f255f973fa344ead5791b9525d25fb9eae93072",
}
SIZES = frozenset({12, 13, 15, 17})


def story_data():
    return json.loads(STORY.read_text(encoding="utf-8"))


def case_data(number, *, mystery_count=6, video=(1,)):
    """The story fixture's case, moved to another mystery number as the factory would write it."""
    data = story_data()
    offset = (number - 1) * 4
    for puzzle in data["puzzles"]:
        old = puzzle["position"]
        puzzle["position"] = old + offset
        puzzle["mystery"] = number
        for grid in puzzle["grids"]:
            grid["grid_id"] = grid["grid_id"].replace(f"p{old}-", f"p{old + offset}-", 1)
    for chapter in data["case"]["chapters"]:
        if chapter["kind"] == "puzzle":
            chapter["puzzle"] += offset
    data["story"]["cases"][0]["position"] = number
    data["case"]["number"] = number
    data["case"]["book_only_remaining"] = mystery_count - len(video)
    data["book"]["mystery_count"] = mystery_count
    data["book"]["puzzle_count"] = mystery_count * 4
    for entry in data["assets"]["case_art"]:
        entry["mystery"] = number
    return data


def text_of(data):
    return json.dumps(data, sort_keys=True)


def files_of(*numbers, **change):
    return {
        f"video_pack/case-{number:03}.json": text_of(case_data(number, video=numbers, **change))
        for number in numbers
    }


def load(files):
    return parse_book_files(files, video_grid_sizes=SIZES)


@pytest.mark.parametrize("path", PINNED_SHA256, ids=lambda path: path.name)
def test_sample_file_is_unchanged_and_parses(path):
    assert hashlib.sha256(path.read_bytes()).hexdigest() == PINNED_SHA256[path]
    book = parse_pack(path.read_text(encoding="utf-8"), video_grid_sizes=SIZES)
    assert book.amazon_url == "https://www.amazon.com/dp/B000000000"
    # The small book is published with a stale cover, so the factory gives it no licence.
    assert all("cover_pdf.licence" in warning for warning in book.warnings)


def test_a_book_without_cases_is_one_pack():
    book = load({"video_pack.json": SMALL.read_text(encoding="utf-8")})
    assert (book.total_puzzles, book.total_mysteries, book.filmed) == (2, 0, ())
    assert book.book_only_remaining is None


def test_one_case_pack_alone_is_refused_as_a_whole_book():
    with pytest.raises(PackError, match="video_pack"):
        load({"video_pack.json": STORY.read_text(encoding="utf-8")})


def test_case_packs_merge_by_mystery_number():
    book = load(files_of(1, 2, 5))
    assert book.filmed == (1, 2, 5)
    assert [puzzle.case.mystery for puzzle in book.puzzles[::4]] == [1, 2, 5]
    assert book.story.mystery(5).number == 5
    assert book.story.mystery(3) is None
    mystery, puzzles = find_mystery(book, 5)
    assert (mystery.number, [puzzle.position for puzzle in puzzles]) == (5, [17, 18, 19, 20])
    assert (book.total_puzzles, book.total_mysteries, book.book_only_remaining) == (24, 6, 3)
    scenes = [asset for asset in book.assets if asset.role.startswith("case_art")]
    assert [asset.mystery for asset in scenes] == [1, 2, 5]
    assert sum(asset.role == "cover_pdf" for asset in book.assets) == 1


def test_each_mystery_gets_its_own_picture():
    scenes = tuple(
        ArtImage(f"case-{number}.png", 4, 3, f"case-{number}.svg") for number in (1, 2, 5)
    )
    art = ArtSet(scenes, None, scene_mysteries=(1, 2, 5))
    # The index is the mystery number less 1, as the renderer passes it.
    assert art.scene(4).source == "case-5.svg"
    assert art.scene(1).source == "case-2.svg"


def broken(change):
    data = story_data()
    change(data)
    return text_of(data)


@pytest.mark.parametrize(
    ("change", "where"),
    [
        (lambda d: d.update(format_version=8), "format_version"),
        (lambda d: d.update(format_version=1), "format_version"),
        (lambda d: d.pop("case"), "case"),
        (lambda d: d.pop("export"), "export"),
        (lambda d: d["case"].update(number=2), "number"),
        (lambda d: d["case"]["solution"].update(item="Rope"), "solution"),
        (lambda d: d["case"].update(clues=["Another clue."]), "clues"),
        (lambda d: d["case"]["chapters"].pop(1), "chapters"),
        (lambda d: d["case"].update(book_only_remaining=2), "book_only_remaining"),
        (lambda d: d["case"]["notes"].update(suspects=[{"name": "Nobody"}]), "name"),
        (lambda d: d["story"]["cases"].append(copy.deepcopy(d["story"]["cases"][0])), "cases"),
        (lambda d: d["book"].update(amazon_url="https://example.com/dp/B000000000"), "amazon"),
        (lambda d: d["book"].update(amazon_url="https://www.amazon.com/dp/B0/x"), "amazon"),
        (lambda d: d["assets"]["case_art"][0].update(mystery=2), "mystery"),
        (lambda d: d["assets"]["case_art"][0]["png"].update(path="../case-001.png"), "png"),
        (lambda d: d["export"].update(interior_sha256="abc"), "interior_sha256"),
    ],
)
def test_bad_case_pack_is_rejected(change, where):
    with pytest.raises(PackError, match=where):
        parse_pack(broken(change), video_grid_sizes=SIZES)


@pytest.mark.parametrize(
    ("change", "where"),
    [
        (lambda d: d["book"].update(title="Another Title"), "book.title"),
        (lambda d: d["export"].update(interior_sha256="0" * 64), "export"),
        (lambda d: d["assets"]["cover_pdf"].update(sha256="0" * 64), "cover"),
        (lambda d: d["case"].update(book_only_remaining=3), "book_only_remaining"),
    ],
)
def test_case_packs_of_different_exports_are_rejected(change, where):
    files = files_of(1, 2)
    second = json.loads(files["video_pack/case-002.json"])
    change(second)
    files["video_pack/case-002.json"] = text_of(second)
    with pytest.raises(PackError, match=where):
        load(files)


def test_each_export_hash_of_the_notes_may_differ():
    files = files_of(1, 2)
    second = json.loads(files["video_pack/case-002.json"])
    second["export"]["notes_sha256"] = "0" * 64
    files["video_pack/case-002.json"] = text_of(second)
    assert load(files).filmed == (1, 2)


def test_a_missing_case_pack_is_rejected():
    files = files_of(1, 2)
    del files["video_pack/case-002.json"]
    with pytest.raises(PackError, match="2 cases are marked video"):
        load(files)


@pytest.fixture
def factory(tmp_path):
    """A factory folder with the case packs of mysteries 1 and 2 and the files they name."""
    root = tmp_path / "kdp"
    folder = root / "book" / "out" / "story_fixture" / "video_pack"
    folder.mkdir(parents=True)

    def stored(relative):
        target = root / current_path(relative)
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            target.write_bytes(relative.encode())
        return hashlib.sha256(target.read_bytes()).hexdigest()

    for number in (1, 2):
        data = case_data(number, video=(1, 2))
        assets = data["assets"]
        for entry in assets["case_art"]:
            entry["path"] = f"assets/books/story_fixture/interior/case-{number}.svg"
            entry["png"]["path"] = f"out/story_fixture/video_pack/case-{number:03}.png"
        entries = [assets["cover_pdf"], assets["cover_art"]] if "cover_art" in assets else []
        entries = entries or [assets["cover_pdf"]]
        entries += assets["case_art"] + [entry["png"] for entry in assets["case_art"]]
        for character in assets.get("characters", []):
            entries += [character["full"], *character["parts"]]
        for entry in entries:
            entry["sha256"] = stored(entry["path"])
            if entry["licence"] is not None:
                stored(entry["licence"])
        (folder / f"case-{number:03}.json").write_text(text_of(data), encoding="utf-8")
    return folder


def run_import(folder, books, *, replace=False):
    return import_book(
        FilesystemPackSource(folder),
        FilesystemBookStore(books),
        video_grid_sizes=SIZES,
        replace=replace,
    )


def test_import_stores_every_case_pack_and_loads_it_again(factory, tmp_path):
    books = tmp_path / "input" / "books"
    result = run_import(factory, books)
    assert "video_pack/case-001.json" in result.files
    assert "video_pack/case-002.json" in result.files
    assert not any(name.endswith(".png") for name in result.files)  # assets are read in place
    assert load_imported_book(tmp_path, "story_fixture", SIZES).filmed == (1, 2)


def test_failed_import_leaves_the_stored_book_unchanged(factory, tmp_path):
    books = tmp_path / "input" / "books"
    run_import(factory, books)
    stored = books / "story_fixture"
    before = {path: path.read_bytes() for path in stored.rglob("*") if path.is_file()}
    picture = factory.parents[3] / "book" / "out" / "story_fixture" / "video_pack" / "case-002.png"
    picture.write_bytes(b"changed")
    with pytest.raises(PackError, match="sha256"):
        run_import(factory, books, replace=True)
    assert {path: path.read_bytes() for path in stored.rglob("*") if path.is_file()} == before


def test_import_copies_the_cold_open_fact_sheet_unchanged(factory, tmp_path):
    books = tmp_path / "input" / "books"
    sheet = b"TYPE: culprit\r\nVICTIM: a guest\n"
    (factory / "case-002-cold-open.md").write_bytes(sheet)
    result = run_import(factory, books)
    assert "video_pack/case-002-cold-open.md" in result.files
    stored = books / "story_fixture" / "video_pack" / "case-002-cold-open.md"
    assert stored.read_bytes() == sheet
    # The stored book still loads: the sheet is not read as a pack.
    assert load_imported_book(tmp_path, "story_fixture", SIZES).filmed == (1, 2)


def test_a_fact_sheet_without_its_case_pack_is_refused(factory, tmp_path):
    (factory / "case-003-cold-open.md").write_text("TYPE: culprit\n", encoding="utf-8")
    with pytest.raises(PackError, match="no case pack"):
        run_import(factory, tmp_path / "books")


def test_a_fact_sheet_that_is_not_utf8_is_refused(factory, tmp_path):
    (factory / "case-001-cold-open.md").write_bytes(b"TYPE: \xff\n")
    with pytest.raises(PackError, match="UTF-8"):
        run_import(factory, tmp_path / "books")


def test_commands_take_the_case_folder(factory, tmp_path, capsys):
    assert main(["check-pack", str(factory)]) == 0
    assert "2 mysteries in the packs" in capsys.readouterr().out
    # `import-book` reads the grid sizes from the config of its root.
    (tmp_path / "config").mkdir()
    shutil.copy(Path(__file__).parents[1] / "config" / "video.toml", tmp_path / "config")
    assert main(["--root", str(tmp_path), "import-book", str(factory)]) == 0
    assert (tmp_path / "input" / "books" / "story_fixture" / "video_pack").is_dir()


def book_theme(video_mysteries=(), cap=3):
    return BookTheme(None, "story", cap, video_mysteries)


def test_the_packs_say_which_cases_are_filmed():
    book = load(files_of(1, 2, 5))
    assert theme_for_book(book_theme(), book).video_mysteries == (1, 2, 5)
    assert theme_for_book(book_theme((5, 2, 1)), book).video_mysteries == (1, 2, 5)
    assert theme_for_book(None, book) is None
    assert book_only_count(book, book_theme(cap=5)) == 3


@pytest.mark.parametrize("theme", [book_theme((1, 2, 3)), book_theme(cap=2)])
def test_config_that_disagrees_with_the_packs_is_refused(theme):
    with pytest.raises(PackError, match="book-themes"):
        theme_for_book(theme, load(files_of(1, 2, 5)))


def test_the_book_only_check_says_what_it_cannot_see(spec_of_case_one):
    book = load(files_of(1, 2))
    checks = book_checks(book, spec_of_case_one, theme_for_book(book_theme(), book), [], [])
    leak = next(check for check in checks if check.name == "Book-only cases")
    assert "not checked" in leak.detail


@pytest.fixture
def spec_of_case_one():
    class Spec:
        mystery = 1
        breaks = ()
        lines = {"teaser_book": "4 cases", "teaser_close": "4 cases"}

    return Spec()


@pytest.mark.parametrize(
    "path",
    [
        "video_pack/case-009.json",
        "Video_Pack/extra.svg",
        "VIDEO_PACK.JSON",
        "video_pack./a.svg",
        "video_pack.json::$DATA",
    ],
)
def test_an_asset_cannot_take_the_place_of_a_pack(factory, tmp_path, path):
    pack = factory / "case-001.json"
    data = json.loads(pack.read_text(encoding="utf-8"))
    data["assets"]["case_art"][0]["path"] = path
    pack.write_text(text_of(data), encoding="utf-8")
    with pytest.raises(PackError, match="must not use the name"):
        run_import(factory, tmp_path / "books")


def test_the_owners_amazon_link_wins_over_the_packs():
    upload = UploadSettings.__new__(UploadSettings)
    object.__setattr__(upload, "amazon_links", {"mine": "https://amzn.to/own"})
    assert upload.link_for("mine", "https://www.amazon.com/dp/B000000000") == "https://amzn.to/own"
    assert upload.link_for("other", "https://www.amazon.com/dp/B000000000").endswith("B000000000")
    assert upload.link_for("other") == ""
