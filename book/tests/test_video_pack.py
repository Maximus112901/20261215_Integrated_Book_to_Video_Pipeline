"""video-pack and video pack format 5 (ADR 0027, 0034, 0038, 0042, 0043)."""

import hashlib
import json
import re
from pathlib import Path

import pytest
from briefs import add_brief_to_file
from pack_contract.book_files import parse_book_files
from rich_fixtures import rich_mystery_reply
from story_fixtures import (
    PHRASE,
    cold_open_sheet,
    finale_reply,
    make_book,
    mystery_reply,
    narrative_finale_reply,
    write_reply,
)

from puzzlebook.cli import main
from puzzlebook.config import DEFAULT_CONFIG_PATH, load_config
from puzzlebook.core.build import generate_puzzles
from puzzlebook.core.models import BookSpec, PuzzleContent
from puzzlebook.design.design_folder import has_cover_design
from puzzlebook.export import CoverChange
from puzzlebook.video_pack import (
    VIDEO_GRIDS,
    build_document,
    pack_path,
    pdf_problems,
    placement_problems,
    render_document,
)
from puzzlebook.video_pack_checks import VIDEO_SIZES, document_problems

REPLY = Path(__file__).parent / "fixtures" / "replies" / "valid.txt"
PACKS = Path(__file__).resolve().parents[2] / "contract" / "tests" / "fixtures" / "video_pack"
FIXTURE = PACKS / "small_v6.video_pack.json"
EXPORT_FILES = {"interior.pdf", "cover.pdf", "listing.md", "disclosure.md", "provenance.json"}
EXPORT_FILES |= {"book.json"}
REPORTLAB = ["--renderer", "reportlab", "--template", "band"]

SMALL_BOOK = BookSpec(
    title="Fixture Book",
    author="Test Author",
    seed=42,
    page_count=8,
    params={"size": 10, "difficulty": "medium"},
    puzzles=[
        PuzzleContent(subtheme="Fruit", words=["APPLE", "PEAR", "PLUM", "FIG TREE"]),
        PuzzleContent(subtheme="Flowers", words=["ROSE", "TULIP", "DAISY", "LILY"]),
    ],
)
SMALL_INFO = {
    "slug": "fixture",
    "title": "Fixture Book",
    "theme": "Fixture",
    "grid_size": 10,
    "difficulty": "medium",
    "seed": 42,
    "amazon_url": "https://www.amazon.com/dp/B000000000",  # invented
    "series_line": None,
    "puzzle_count": 2,
    "mystery_count": 0,
}
# Made up, like the cover hash below.
SMALL_EXPORT = {
    "book_json_sha256": hashlib.sha256(b"book.json").hexdigest(),
    "interior_sha256": hashlib.sha256(b"interior").hexdigest(),
}
# Made up for the shared fixture: the hash is of the bytes b"cover", not of a real file.
SMALL_ASSETS = {
    "cover_pdf": {
        "licence": None,
        "path": "out/fixture/cover.pdf",
        "sha256": hashlib.sha256(b"cover").hexdigest(),
    },
    "case_art": [],
}


def small_document() -> dict:
    config = load_config()
    printed = generate_puzzles(SMALL_BOOK, config)
    document = build_document(SMALL_BOOK, config, SMALL_INFO, printed, None, SMALL_ASSETS)
    document["export"] = SMALL_EXPORT
    return document


def test_placement_problems_names_each_way_a_grid_can_be_wrong():
    rows = ["CATX", "XXXX", "XXXX", "XXXX"]
    good = [{"word": "CAT", "row": 0, "col": 0, "dr": 0, "dc": 1}]
    assert placement_problems(rows, good, {"CAT"}) == []
    assert placement_problems(rows, [{**good[0], "word": "COT"}])  # cells spell CAT
    assert placement_problems(rows, [{**good[0], "col": 2}])  # runs off the right edge
    assert placement_problems(rows, [{**good[0], "dc": 2}])  # not a unit step
    assert placement_problems(rows, [{**good[0], "dr": 0, "dc": 0}])  # no direction
    assert placement_problems(rows, good, {"CAT", "DOG"})  # a word has no placement
    assert placement_problems(rows, [*good, *good])  # placed twice
    assert placement_problems(["CAT", "XXXX", "XXXX", "XXXX"], good)  # a short row
    assert placement_problems(["CAT1", "XXXX", "XXXX", "XXXX"], good)  # not A-Z
    # Reading backwards and down-left are legal on a hard grid.
    backwards = ["XXXX", "XTAC", "XXXX", "XXXX"]
    assert (
        placement_problems(backwards, [{"word": "CAT", "row": 1, "col": 3, "dr": 0, "dc": -1}])
        == []
    )


def test_pdf_problems_compares_each_printed_grid_letter_for_letter():
    rows = [["AB", "CD"], ["EF", "GH"]]

    def page(number: int, grid: str) -> str:
        letters = "\n".join(grid)
        return f"Puzzle {number}\nA caption line\n{letters}\nWORD\nANOTHER"

    pages = ["Cover", page(1, "ABCD"), "Solutions", page(2, "EFGH")]
    assert pdf_problems(pages, rows) == []
    assert "puzzle 2" in pdf_problems([pages[1], page(2, "EFGX")], rows)[0]
    assert pdf_problems([pages[1]], rows)  # a puzzle page is missing


def test_the_shared_fixture_is_the_current_format():
    document = small_document()
    assert FIXTURE.read_bytes() == render_document(document), (
        "video_pack.json changed: this is a contract change, so decide the format_version "
        "and then refresh contract/tests/fixtures/video_pack/ and the pack contract"
    )
    assert document["format_version"] == 6 and "story" not in document
    assert document_problems(document) == []
    for puzzle in document["puzzles"]:
        sources = [grid["source"] for grid in puzzle["grids"]]
        assert sources.count("print") == 1 and sources[0] == "print"
        assert [grid["size"] for grid in puzzle["grids"][1:]] == [size for size, _ in VIDEO_GRIDS]
        assert (
            puzzle["words"] == sorted(puzzle["words"])
            and "FIG TREE" in document["puzzles"][0]["words"]
        )
        for grid in puzzle["grids"]:
            assert placement_problems(grid["rows"], grid["placements"]) == []
    # A display form keeps its space; its placement does not.
    fig = [p for p in document["puzzles"][0]["grids"][0]["placements"] if p["word"] == "FIGTREE"]
    assert len(fig) == 1


def test_a_grid_with_no_room_is_skipped_and_the_rest_are_kept():
    book = SMALL_BOOK.model_copy(
        update={
            "params": {"size": 8, "difficulty": "medium"},
            # No letter is shared, so five 4-letter words need 20 cells, and a 4x4 grid has 16.
            "puzzles": [
                PuzzleContent(subtheme="X", words=["ABCD", "EFGH", "IJKL", "MNOP", "QRST"])
            ],
        }
    )
    config = load_config()
    printed = generate_puzzles(book, config)
    document = build_document(
        book, config, SMALL_INFO, printed, None, SMALL_ASSETS, ((4, "easy"), (8, "hard"))
    )
    assert [item["grid_id"] for item in document["skipped"]] == ["p1-v4-easy"]
    assert [grid["grid_id"] for grid in document["puzzles"][0]["grids"]] == [
        "p1-print",
        "p1-v8-hard",
    ]


def test_a_failed_placement_check_stops_the_document(monkeypatch):
    monkeypatch.setattr("puzzlebook.video_pack.placement_problems", lambda *_: ["CAT: spells COT"])
    config = load_config()
    printed = generate_puzzles(SMALL_BOOK, config)
    with pytest.raises(ValueError, match="Puzzle 1 fails the placement check"):
        build_document(SMALL_BOOK, config, SMALL_INFO, printed, None, SMALL_ASSETS)


def test_the_same_input_gives_the_same_bytes():
    assert render_document(small_document()) == render_document(small_document())


def test_the_cover_path_follows_the_export_folder(tmp_path):
    repo = tmp_path / "repo"  # pack paths are relative to the repository, above the book folder
    project = repo / "book"
    inside = repo / "scratch" / "garden"
    assert pack_path(inside / "cover.pdf", project, inside) == "scratch/garden/cover.pdf"
    outside = tmp_path / "elsewhere"
    assert pack_path(outside / "cover.pdf", project, outside) == "cover.pdf"
    # A case pack sits one folder down from the cover.
    assert pack_path(outside / "cover.pdf", project, outside / "video_pack") == "../cover.pdf"


def _plain_book(tmp_path) -> list[str]:
    db = ["--db", str(tmp_path / "t.db")]
    new = ["new-book", "--slug", "garden", "--title", "Garden Word Search", "--author", "A"]
    assert main([*db, *new, "--theme", "Garden", "--seed", "1", "--puzzles", "2"]) == 0
    add_brief_to_file(tmp_path / "t.db", "garden")
    paste = ["save-reply", "--book", "garden", "--chatbot", "Bot", "--file", str(REPLY)]
    assert main([*db, *paste, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    return db


def _export(db, folder) -> int:
    command = ["export", "--book", "garden", *REPORTLAB, "--keyword", "Garden"]
    related = ["--related", "Plants", "--related", "Flowers"]
    return main([*db, *command, *related, "--out", str(folder)])


def _record_asin(db, slug) -> None:
    assert main([*db, "mark-published", "--book", slug, "--asin", "B000000001"]) == 0


def test_a_plain_book_writes_one_new_file_and_leaves_the_export_alone(tmp_path, capsys):
    db = _plain_book(tmp_path)
    folder = tmp_path / "out"
    assert _export(db, folder) == 0
    before = {path.name: path.read_bytes() for path in folder.iterdir()}
    # No ASIN yet: the pack is written with no Amazon link, and `release` will refuse the video.
    assert main([*db, "video-pack", "--book", "garden", "--out", str(folder)]) == 0
    printed = capsys.readouterr().out
    assert "no ASIN" in printed and "2 puzzles" in printed
    unlinked = json.loads((folder / "video_pack.json").read_bytes())
    assert unlinked["book"]["amazon_url"] is None and unlinked["format_version"] == 6
    _record_asin(db, "garden")

    assert main([*db, "video-pack", "--book", "garden", "--out", str(folder)]) == 0
    assert "Wrote" in capsys.readouterr().out  # the link changed the file
    assert {path.name for path in folder.iterdir()} == EXPORT_FILES | {"video_pack.json"}
    assert all((folder / name).read_bytes() == data for name, data in before.items())

    first = (folder / "video_pack.json").read_bytes()
    pack = json.loads(first)
    provenance = json.loads((folder / "provenance.json").read_text(encoding="utf-8"))
    assert pack["book"]["slug"] == "garden" and pack["book"]["seed"] == 1
    assert [puzzle["type"] for puzzle in pack["puzzles"]] == ["wordsearch", "wordsearch"]
    prints = [puzzle["grids"][0] for puzzle in pack["puzzles"]]
    assert [grid["seed"] for grid in prints] == provenance["algorithm"]["puzzle_seeds"]
    assert (
        pack["assets"]["cover_pdf"]["sha256"]
        == hashlib.sha256((folder / "cover.pdf").read_bytes()).hexdigest()
    )
    assert pack["assets"]["cover_pdf"]["path"] == "cover.pdf"  # the folder is outside the project
    info = pack["book"]
    assert info["amazon_url"] == "https://www.amazon.com/dp/B000000001"
    assert (info["puzzle_count"], info["mystery_count"], info["series_line"]) == (2, 0, None)
    interior = (folder / "interior.pdf").read_bytes()
    assert pack["export"]["interior_sha256"] == hashlib.sha256(interior).hexdigest()

    assert main([*db, "video-pack", "--book", "garden", "--out", str(folder)]) == 0
    assert "Unchanged" in capsys.readouterr().out  # a second run changes nothing
    assert (folder / "video_pack.json").read_bytes() == first


def test_video_pack_refuses_without_a_current_export_and_writes_nothing(tmp_path, capsys):
    db = _plain_book(tmp_path)
    folder = tmp_path / "out"
    assert main([*db, "video-pack", "--book", "garden", "--out", str(folder)]) == 1
    captured = capsys.readouterr()
    assert "none yet" in captured.out + captured.err

    assert _export(db, folder) == 0
    words = json.loads((folder / "book.json").read_text(encoding="utf-8"))["lists"][0]["words"]
    edit = ["edit-list", "--book", "garden", "--position", "1", "--words"]
    edit.append(",".join(["GRAPEFRUIT", *words[1:]]))
    assert main([*db, *edit]) == 0
    assert main([*db, "video-pack", "--book", "garden", "--out", str(folder)]) == 1
    assert not (folder / "video_pack.json").exists()


def _project(tmp_path, monkeypatch, repeats: int = 6) -> Path:
    """A throwaway project folder, so case notes never land in the real designs/."""
    config = load_config()
    root = tmp_path / "project"
    for name in (config.content.trademark_file, config.content.profanity_file):
        (root / name).parent.mkdir(parents=True, exist_ok=True)
        (root / name).write_bytes((DEFAULT_CONFIG_PATH.parent / name).read_bytes())
    monkeypatch.setattr("puzzlebook.cli.DEFAULT_CONFIG_PATH", root / "config.toml")
    # The shared story fixture reuses words more often than the real repeat limit allows, and
    # export checks that limit again, so it is raised here. Nothing else is changed.
    looser = config.content.model_copy(update={"max_word_repeats": repeats})
    patched = config.model_copy(update={"content": looser})
    monkeypatch.setattr("puzzlebook.cli.load_config", lambda: patched)
    return root


def _mark(notes: Path, use: str) -> None:
    text = notes.read_text(encoding="utf-8")
    notes.write_text(re.sub(r'^use = "\w*"', f'use = "{use}"', text, flags=re.M), "utf-8")


def test_a_story_book_writes_a_pack_for_each_video_case_only(tmp_path, monkeypatch, capsys):
    root = _project(tmp_path, monkeypatch)
    database = make_book(tmp_path)
    db = ["--db", str(database)]
    assert main([*db, "set-story", "--book", "cruise", "--pack", "cruise.v1"]) == 0
    replies = [("finale", finale_reply()), ("1", mystery_reply()), ("2", mystery_reply("Rome", 5))]
    for part, reply in replies:
        path = write_reply(tmp_path, f"{part}.json", reply)
        save = ["save-cases", "--book", "cruise", "--chatbot", "Claude Code (test)"]
        assert main([*db, *save, "--part", part, "--file", str(path)]) == 0
    folder = root / "out"  # inside the project: a '..' path in a pack is never importable
    export = ["export", "--book", "cruise", *REPORTLAB, "--keyword", "Cruise"]
    assert main([*db, *export, "--related", "A", "--related", "B", "--out", str(folder)]) == 0
    _record_asin(db, "cruise")
    command = [*db, "video-pack", "--book", "cruise", "--out", str(folder)]
    status = [*db, "status", "--book", "cruise", "--out", str(folder)]
    capsys.readouterr()

    assert main(command) == 1  # no notes yet
    assert main([*db, "case-notes", "--book", "cruise"]) == 0
    notes = [
        root / "designs" / "cruise" / "case_notes" / f"case-{number}.toml" for number in (1, 2)
    ]
    assert main(command) == 1  # not marked
    for path in notes:
        _mark(path, "video")
    assert main(command) == 1  # more than half
    assert "at most half" in capsys.readouterr().err
    for path in notes:
        _mark(path, "book_only")
    assert main(command) == 1  # no video case
    assert not (folder / "video_pack").exists()

    _mark(notes[0], "video")
    typed = notes[0].read_bytes()
    assert main([*db, "case-notes", "--book", "cruise"]) == 0
    assert notes[0].read_bytes() == typed  # never overwritten
    capsys.readouterr()
    assert main(command) == 1  # no cold open sheet (ADR 0043)
    assert "run cold-open first" in capsys.readouterr().err
    cold_open = [*db, "cold-open", "--book", "cruise"]
    assert main(cold_open) == 1  # the prefilled sheet still has blanks
    sheets = [root / "designs" / "cruise" / "cold_open" / f"case-{n}.md" for n in (1, 2)]
    assert sheets[0].is_file() and not sheets[1].exists()  # only the video case gets one
    assert "empty: VICTIM" in capsys.readouterr().out
    sheets[0].write_bytes(cold_open_sheet(1, replies[1][1]).encode("utf-8"))
    assert main(cold_open) == 0
    capsys.readouterr()
    assert main(command) == 0
    pack_files = sorted(path.name for path in (folder / "video_pack").iterdir())
    assert pack_files == ["case-001-cold-open.md", "case-001.json", "index.json"]
    index = json.loads((folder / "video_pack" / "index.json").read_bytes())
    assert index == {"format_version": 6, "held_cases": []}
    copied = (folder / "video_pack" / "case-001-cold-open.md").read_bytes()
    assert copied == sheets[0].read_bytes()
    raw = (folder / "video_pack" / "case-001.json").read_bytes()
    assert b"Rome" not in raw and b"I did it" not in raw  # the other case and the confession

    pack = json.loads(raw)
    assert pack["story"]["pack"] == "cruise.v1"
    assert [case["position"] for case in pack["story"]["cases"]] == [1]
    assert pack["story"]["finale"] == {"position": 0, "subtheme": "Finale", "value": {}}
    first = pack["puzzles"][0]
    missing = pack["story"]["cases"][0]["value"]["missing_words"][0]
    placed = {p["word"] for grid in first["grids"] for p in grid["placements"]}
    assert missing in first["words"] and missing.upper() not in placed
    assert [puzzle["mystery"] for puzzle in pack["puzzles"]] == [1] * 10
    assert pack["book"]["puzzle_count"] == 20 and pack["book"]["mystery_count"] == 2
    assert pack["case"]["book_only_remaining"] == 1
    assert pack["case"]["notes"]["setting"] == "Lisbon" and "mood" not in pack["case"]["notes"]
    assert pack["case"]["clues"][0] == first["clue"] and first["clue"].endswith(".")
    assert [entry["kind"] for entry in pack["case"]["chapters"]] == ["puzzle"] * 10

    capsys.readouterr()
    assert main(status) == 0
    printed = capsys.readouterr().out
    assert "Video pack: current" in printed
    assert f"Export in {folder}: current" in printed  # notes do not touch the export
    assert not has_cover_design(root / "designs" / "cruise")

    approved = sheets[0].read_bytes()
    sheets[0].write_bytes(approved.replace(b"11:40 PM", b"11:50 PM"))
    assert main(status) == 0
    assert "out of date: case-001.json" in capsys.readouterr().out
    sheets[0].write_bytes(approved)

    _mark(notes[0], "book_only")
    _mark(notes[1], "video")
    assert main(status) == 0
    stale = capsys.readouterr().out
    assert "out of date: case-001.json" in stale and "not written: case-002.json" in stale
    sheets[1].parent.mkdir(exist_ok=True)
    sheets[1].write_bytes(cold_open_sheet(2, replies[2][1]).encode("utf-8"))
    assert main(command) == 0
    pack_files = sorted(path.name for path in (folder / "video_pack").iterdir())
    assert pack_files == ["case-002-cold-open.md", "case-002.json", "index.json"]

    # A corrected ASIN leaves the written link wrong.
    assert main([*db, "mark-published", "--book", "cruise", "--asin", "B000000002"]) == 0
    capsys.readouterr()
    assert main(status) == 0
    assert "out of date: case-002.json" in capsys.readouterr().out

    # A refused run still takes away the pack of a case now kept for the book.
    _mark(notes[1], "book_only")
    assert main(command) == 1
    assert [path.name for path in (folder / "video_pack").iterdir()] == ["index.json"]


def test_a_rich_book_writes_format_7_that_the_video_reader_solves(tmp_path, monkeypatch, capsys):
    """Round trip (ADR 0009): the book writes the richer board, and the shared reader checks that
    the clues still leave one answer."""
    root = _project(tmp_path, monkeypatch)
    db = ["--db", str(make_book(tmp_path))]
    assert main([*db, "set-story", "--book", "cruise", "--pack", "cruise.v4"]) == 0
    replies = [
        ("finale", narrative_finale_reply()),
        ("1", rich_mystery_reply()),
        ("2", rich_mystery_reply("Rome")),
    ]
    for part, reply in replies:
        path = write_reply(tmp_path, f"{part}.json", reply)
        save = ["save-cases", "--book", "cruise", "--chatbot", "Claude Code (test)"]
        assert main([*db, *save, "--part", part, "--file", str(path)]) == 0
    folder = root / "out"
    export = ["export", "--book", "cruise", *REPORTLAB, "--keyword", "Cruise"]
    assert main([*db, *export, "--related", "A", "--related", "B", "--out", str(folder)]) == 0
    _record_asin(db, "cruise")
    assert main([*db, "case-notes", "--book", "cruise"]) == 0
    notes = [root / "designs" / "cruise" / "case_notes" / f"case-{n}.toml" for n in (1, 2)]
    _mark(notes[0], "video")
    _mark(notes[1], "book_only")
    cold_open = [*db, "cold-open", "--book", "cruise"]
    assert main(cold_open) == 1
    sheet = root / "designs" / "cruise" / "cold_open" / "case-1.md"
    sheet.write_bytes(cold_open_sheet(1, replies[1][1]).encode("utf-8"))
    assert main(cold_open) == 0
    capsys.readouterr()
    command = [*db, "video-pack", "--book", "cruise", "--out", str(folder)]
    assert main(command) == 0, capsys.readouterr().err

    pack_folder = folder / "video_pack"
    pack = json.loads((pack_folder / "case-001.json").read_bytes())
    assert pack["format_version"] == 7
    assert any("also" in clue for clue in pack["story"]["cases"][0]["value"]["clues"])
    book = parse_book_files(_read_folder(pack_folder), video_grid_sizes=VIDEO_SIZES)
    mystery = book.story.mysteries[0]
    assert mystery.herrings == (0,) and len(mystery.steps) == 2
    assert len(mystery.facts()) > len(mystery.clues)
    capsys.readouterr()
    assert main([*db, "status", "--book", "cruise", "--out", str(folder)]) == 0
    assert "Video pack: current" in capsys.readouterr().out


def test_a_made_case_keeps_its_pack_and_needs_no_sheet(tmp_path, monkeypatch, capsys):
    root = _project(tmp_path, monkeypatch, repeats=12)  # a 40-puzzle book repeats more
    db = ["--db", str(make_book(tmp_path, puzzles=40))]
    assert main([*db, "set-story", "--book", "cruise", "--pack", "cruise.v1"]) == 0
    ports = ["Lisbon", "Rome", "Oslo", "Malta"]
    replies = {number: mystery_reply(ports[number - 1], number + 3) for number in range(1, 5)}
    parts = [(str(number), reply) for number, reply in replies.items()]
    for part, reply in [("finale", finale_reply(PHRASE * 2)), *parts]:
        path = write_reply(tmp_path, f"{part}.json", reply)
        save = ["save-cases", "--book", "cruise", "--chatbot", "Claude Code (test)"]
        assert main([*db, *save, "--part", part, "--file", str(path)]) == 0
    folder = root / "out"  # inside the project: a '..' path in a pack is never importable
    export = ["export", "--book", "cruise", *REPORTLAB, "--keyword", "Cruise"]
    assert main([*db, *export, "--related", "A", "--related", "B", "--out", str(folder)]) == 0
    _record_asin(db, "cruise")
    assert main([*db, "case-notes", "--book", "cruise"]) == 0
    designs = root / "designs" / "cruise"
    notes = {n: designs / "case_notes" / f"case-{n}.toml" for n in replies}
    for number, use in {1: "video", 2: "book_only", 3: "book_only", 4: "book_only"}.items():
        _mark(notes[number], use)
    for number in (1, 3):
        sheet = designs / "cold_open" / f"case-{number}.md"
        sheet.parent.mkdir(exist_ok=True)
        sheet.write_bytes(cold_open_sheet(number, replies[number]).encode("utf-8"))
    command = [*db, "video-pack", "--book", "cruise", "--out", str(folder)]
    assert main(command) == 0
    pack_folder = folder / "video_pack"
    case_1 = {path.name: path.read_bytes() for path in pack_folder.glob("case-001*")}

    # Case 1's video is made: a changed sheet no longer matters, and case 3 is packed beside it.
    _mark(notes[1], "made")
    _mark(notes[3], "video")
    (designs / "cold_open" / "case-1.md").write_text("TYPE: culprit\n", encoding="utf-8")
    capsys.readouterr()
    assert main(command) == 0
    assert "Kept the packs of made case(s) 1" in capsys.readouterr().out
    assert {path.name: path.read_bytes() for path in pack_folder.glob("case-001*")} == case_1
    assert (pack_folder / "case-003.json").is_file()
    index = json.loads((pack_folder / "index.json").read_bytes())
    assert index["held_cases"] == [1]  # a made case is held: its pack is frozen
    pack = json.loads((pack_folder / "case-003.json").read_text(encoding="utf-8"))
    assert pack["case"]["book_only_remaining"] == 2  # a made case is not kept for the book

    assert main([*db, "status", "--book", "cruise", "--out", str(folder)]) == 0
    assert "Video pack: current (2 file(s)); kept as made: case 1" in capsys.readouterr().out
    assert main([*db, "cold-open", "--book", "cruise"]) == 0
    assert "Case 1: made, so its sheet is not checked" in capsys.readouterr().out

    _mark(notes[2], "made")  # 3 of 4 cases would be videos
    assert main(command) == 1
    assert "at most half" in capsys.readouterr().err
    _mark(notes[2], "book_only")
    _mark(notes[3], "made")  # nothing left to write
    assert main(command) == 1
    assert "No case is marked 'video'" in capsys.readouterr().err
    assert {path.name: path.read_bytes() for path in pack_folder.glob("case-001*")} == case_1


def test_a_published_book_is_accepted_when_only_its_cover_changed(tmp_path, monkeypatch, capsys):
    db = _plain_book(tmp_path)
    folder = tmp_path / "out"
    assert _export(db, folder) == 0
    command = [*db, "video-pack", "--book", "garden", "--out", str(folder)]
    changed = CoverChange("designs/garden changed since the export")
    monkeypatch.setattr("puzzlebook.stage.cover_change", lambda *_: changed)

    assert main(command) == 1  # not published
    _record_asin(db, "garden")
    capsys.readouterr()
    assert main(command) == 0
    assert "changed since the export" in capsys.readouterr().out
    assets = json.loads((folder / "video_pack.json").read_bytes())["assets"]
    assert assets["cover_pdf"]["licence"] is None and "cover_art" not in assets
    cover = (folder / "cover.pdf").read_bytes()
    assert assets["cover_pdf"]["sha256"] == hashlib.sha256(cover).hexdigest()

    (folder / "video_pack.json").unlink()
    words = json.loads((folder / "book.json").read_text(encoding="utf-8"))["lists"][0]["words"]
    edit = ["edit-list", "--book", "garden", "--position", "1", "--words"]
    assert main([*db, *edit, ",".join(["GRAPEFRUIT", *words[1:]])]) == 0
    assert main(command) == 1  # a list changed too
    assert not (folder / "video_pack.json").exists()


def _read_folder(pack_folder: Path) -> dict[str, str]:
    """The case folder as the video project reads it (its `read_pack_files`)."""
    return {
        f"video_pack/{path.name}": path.read_text(encoding="utf-8")
        for path in sorted(pack_folder.iterdir())
        if re.fullmatch(r"case-\d{3}\.json|index\.json", path.name)
    }


def test_one_bad_case_is_held_and_the_others_are_written(tmp_path, monkeypatch, capsys):
    root = _project(tmp_path, monkeypatch, repeats=18)  # a 60-puzzle book repeats more
    db = ["--db", str(make_book(tmp_path, puzzles=60))]
    assert main([*db, "set-story", "--book", "cruise", "--pack", "cruise.v1"]) == 0
    ports = ["Lisbon", "Rome", "Oslo", "Malta", "Bari", "Cork"]
    replies = {number: mystery_reply(ports[number - 1], number + 3) for number in range(1, 7)}
    for part, reply in [
        ("finale", finale_reply(PHRASE * 3)),
        *((str(n), r) for n, r in replies.items()),
    ]:
        path = write_reply(tmp_path, f"{part}.json", reply)
        save = ["save-cases", "--book", "cruise", "--chatbot", "Claude Code (test)"]
        assert main([*db, *save, "--part", part, "--file", str(path)]) == 0
    folder = root / "out"
    export = ["export", "--book", "cruise", *REPORTLAB, "--keyword", "Cruise"]
    assert main([*db, *export, "--related", "A", "--related", "B", "--out", str(folder)]) == 0
    assert main([*db, "case-notes", "--book", "cruise"]) == 0
    designs = root / "designs" / "cruise"
    notes = {n: designs / "case_notes" / f"case-{n}.toml" for n in replies}
    for number in replies:
        _mark(notes[number], "video" if number in (1, 3, 5) else "book_only")
    sheets = {n: designs / "cold_open" / f"case-{n}.md" for n in (1, 3, 5)}
    sheets[1].parent.mkdir(exist_ok=True)
    for number in (1, 3):  # case 5 has no sheet
        sheets[number].write_bytes(cold_open_sheet(number, replies[number]).encode("utf-8"))
    command = [*db, "video-pack", "--book", "cruise", "--out", str(folder)]
    pack_folder = folder / "video_pack"
    capsys.readouterr()

    # No ASIN: the packs have no link. Case 5 has no sheet, so it is held, and the run exits 3.
    assert main(command) == 3
    printed = capsys.readouterr().out
    assert "HELD case 5" in printed and "run cold-open first" in printed
    assert sorted(path.name for path in pack_folder.glob("case-*.json")) == [
        "case-001.json",
        "case-003.json",
    ]
    index = json.loads((pack_folder / "index.json").read_bytes())
    assert index == {"format_version": 6, "held_cases": [5]}
    book = parse_book_files(_read_folder(pack_folder), video_grid_sizes=VIDEO_SIZES)
    assert book.filmed == (1, 3) and book.held_cases == (5,) and book.amazon_url == ""

    # A second run changes nothing, and it holds the same case.
    before = {path.name: path.stat().st_mtime_ns for path in pack_folder.iterdir()}
    assert main(command) == 3
    assert {path.name: path.stat().st_mtime_ns for path in pack_folder.iterdir()} == before

    # Case 5 is fixed: three packs, an empty index and exit 0.
    sheets[5].write_bytes(cold_open_sheet(5, replies[5]).encode("utf-8"))
    assert main(command) == 0
    assert json.loads((pack_folder / "index.json").read_bytes())["held_cases"] == []
    assert len(list(pack_folder.glob("case-*.json"))) == 3

    # Case 3 breaks later: it is held, its earlier pack stays, and the folder still reads.
    older = (pack_folder / "case-003.json").read_bytes()
    sheets[3].write_text("TYPE: culprit\n", encoding="utf-8")
    capsys.readouterr()
    assert main(command) == 3
    assert (pack_folder / "case-003.json").read_bytes() == older
    book = parse_book_files(_read_folder(pack_folder), video_grid_sizes=VIDEO_SIZES)
    assert book.held_cases == (3,) and book.filmed == (1, 3, 5)
    assert main([*db, "status", "--book", "cruise", "--out", str(folder)]) == 0
    assert "held back at the last run: case 3" in capsys.readouterr().out
