"""`status` names the stage and gives one next command at every step of the path (E2E-4)."""

import json
from datetime import UTC, datetime
from pathlib import Path

from briefs import add_brief_to_file

from puzzlebook.cli import main
from puzzlebook.config import load_config

REPLIES = Path(__file__).parent / "fixtures" / "replies"
NAMES = Path(__file__).parent / "fixtures" / "names"
HERBS = "BASIL,THYME,SAGE,MINT,DILL,CHIVES,OREGANO,PARSLEY,FENNEL,SORREL,TARRAGON,LAVENDER"


def _db(tmp_path) -> list[str]:
    return ["--db", str(tmp_path / "t.db")]


def _new_book(tmp_path, slug: str = "garden", *extra: str) -> None:
    new = ["new-book", "--slug", slug, "--title", "Garden Word Search", "--author", "A"]
    assert (
        main([*_db(tmp_path), *new, "--theme", "Garden", "--seed", "1", "--puzzles", "2", *extra])
        == 0
    )


def _status(tmp_path, capsys, slug: str = "garden") -> str:
    capsys.readouterr()
    out_folder = str(tmp_path / "out" / slug)
    assert main([*_db(tmp_path), "status", "--book", slug, "--out", out_folder]) == 0
    return capsys.readouterr().out


def _fill_lists(tmp_path, slug: str = "garden") -> None:
    """Names, two replied lists and one typed list: the three lists an 8-page book holds."""
    db = _db(tmp_path)
    names = ["save-subthemes", "--book", slug, "--count", "4", "--chatbot", "Bot"]
    assert main([*db, *names, "--file", str(NAMES / "valid.txt")]) == 0
    reply = ["save-reply", "--book", slug, "--chatbot", "Bot", "--file", str(REPLIES / "valid.txt")]
    assert main([*db, *reply, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    typed = ["type-list", "--book", slug, "--subtheme", "Herbs", "--words"]
    assert main([*db, *typed, HERBS + ",ROSEMARY,CORIANDER,MARJORAM"]) == 0


def _export(tmp_path, slug: str = "garden") -> None:
    command = ["export", "--book", slug, "--renderer", "reportlab", "--template", "band"]
    command += ["--keyword", "Garden"]
    out_folder = str(tmp_path / "out" / slug)
    related = ["--related", "Plants", "--related", "Flowers", "--out", out_folder]
    assert main([*_db(tmp_path), *command, *related]) == 0


def test_a_book_walks_every_stage_with_the_right_next_command(tmp_path, capsys):
    _new_book(tmp_path)

    out = _status(tmp_path, capsys)
    assert "Stage: brief missing" in out
    assert "Next: research, then research-brief --book garden --file <brief.json>" in out

    add_brief_to_file(tmp_path / "t.db", "garden")
    out = _status(tmp_path, capsys)
    assert "Stage: names needed" in out
    assert "Next: subthemes-prompt --book garden --count 3" in out

    names = ["save-subthemes", "--book", "garden", "--count", "4", "--chatbot", "Bot"]
    assert main([*_db(tmp_path), *names, "--file", str(NAMES / "valid.txt")]) == 0
    out = _status(tmp_path, capsys)
    assert "Stage: lists needed" in out
    assert 'Next: prompt --book garden --subtheme "Campfire Foods"' in out

    reply = [
        "save-reply",
        "--book",
        "garden",
        "--chatbot",
        "Bot",
        "--file",
        str(REPLIES / "valid.txt"),
    ]
    assert main([*_db(tmp_path), *reply, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    typed = ["type-list", "--book", "garden", "--subtheme", "Herbs", "--words"]
    assert main([*_db(tmp_path), *typed, HERBS + ",ROSEMARY,CORIANDER,MARJORAM"]) == 0
    out = _status(tmp_path, capsys)
    assert "Stage: ready to export" in out
    assert "Export in" in out and ": none yet" in out
    assert "Next: export --book garden --template <template> --keyword" in out

    _export(tmp_path)
    out = _status(tmp_path, capsys)
    assert "Stage: ready to upload" in out
    assert ": current" in out
    assert "Next: follow the upload checklist (serve), then mark-published --book garden" in out

    # A list edited after the export makes the export out of date; the command is filled in
    # from the saved export so the owner or agent only has to run it.
    herbs = HERBS + ",ROSEMARY,CORIANDER,CHERVIL"
    assert (
        main([*_db(tmp_path), "edit-list", "--book", "garden", "--position", "3", "--words", herbs])
        == 0
    )
    out = _status(tmp_path, capsys)
    assert "Stage: ready to export" in out
    assert ": out of date" in out
    assert (
        "Next: export --book garden --renderer reportlab --template band --palette navy "
        '--keyword "Garden" --related "Plants" --related "Flowers"'
    ) in out

    _export(tmp_path)
    assert "Stage: ready to upload" in _status(tmp_path, capsys)

    assert main([*_db(tmp_path), "mark-published", "--book", "garden"]) == 0
    out = _status(tmp_path, capsys)
    assert "Stage: published" in out
    assert "Next: none; published" in out


def test_a_full_week_blocks_a_book_that_is_exported_and_not_submitted(tmp_path, capsys):
    _new_book(tmp_path)
    add_brief_to_file(tmp_path / "t.db", "garden")
    _fill_lists(tmp_path)
    _export(tmp_path)
    assert "Stage: ready to upload" in _status(tmp_path, capsys)

    # The limit comes from config.toml, so the test follows it instead of a hard-coded number.
    limit = load_config().kdp.quota.per_format_per_week
    today = datetime.now(UTC).date().isoformat()
    for number in range(limit):
        slug = f"other{number}"
        new = ["new-book", "--slug", slug, "--title", "T", "--author", "A", "--theme", "X"]
        assert main([*_db(tmp_path), *new, "--seed", "1"]) == 0
        assert main([*_db(tmp_path), "mark-published", "--book", slug, "--on", today]) == 0

    out = _status(tmp_path, capsys)
    assert "Stage: blocked by the quota" in out
    assert "Blocked from submitting" in out
    assert "Next: wait until" in out and "mark-published --book garden" in out


def test_a_human_only_book_is_pointed_at_the_typed_door_and_never_at_a_brief(tmp_path, capsys):
    _new_book(tmp_path, "garden", "--human-only")
    out = _status(tmp_path, capsys)
    assert "Stage: lists needed" in out
    assert "Next: type-list --book garden --subtheme <name> --words" in out
    assert "research-brief --book" not in out.split("Next:")[1]


def _stale_export_with_cover(tmp_path, capsys, cover: dict) -> str:
    """Export, put `cover` in the saved book.json, make the export stale, and return `status`."""
    tmp_path.mkdir(exist_ok=True)
    _new_book(tmp_path)
    add_brief_to_file(tmp_path / "t.db", "garden")
    _fill_lists(tmp_path)
    _export(tmp_path)
    path = tmp_path / "out" / "garden" / "book.json"
    saved = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps({**saved, "cover": cover}), encoding="utf-8")
    herbs = HERBS + ",ROSEMARY,CORIANDER,CHERVIL"
    edit = ["edit-list", "--book", "garden", "--position", "3", "--words", herbs]
    assert main([*_db(tmp_path), *edit]) == 0
    return _status(tmp_path, capsys)


def test_the_next_export_command_is_rebuilt_from_the_saved_cover(tmp_path, capsys):
    # A format 1 file has no renderer: it came from the ReportLab cover.
    out = _stale_export_with_cover(tmp_path, capsys, {"template": "frame", "palette": "navy"})
    assert "--renderer reportlab --template frame --palette navy --keyword" in out

    out = _stale_export_with_cover(
        tmp_path / "b",
        capsys,
        {"renderer": "edge", "design": "garden", "palette": None, "writer": 'Claude "Code"'},
    )
    assert 'export --book garden --chatbot "Claude `"Code`"" --keyword' in out
    assert "--template" not in out.split("Next:")[1] and "--design" not in out


def test_a_hostile_saved_cover_is_not_copied_into_the_next_command(tmp_path, capsys):
    cover = {"renderer": "edge", "design": "../../secrets", "palette": None, "writer": "x"}
    out = _stale_export_with_cover(tmp_path, capsys, cover)
    assert "secrets" not in out and "--template <template>" in out


def test_a_damaged_export_folder_counts_as_not_exported(tmp_path, capsys):
    _new_book(tmp_path)
    add_brief_to_file(tmp_path / "t.db", "garden")
    _fill_lists(tmp_path)
    _export(tmp_path)
    folder = tmp_path / "out" / "garden"

    (folder / "book.json").write_text("{not json", encoding="utf-8")
    out = _status(tmp_path, capsys)
    assert "Stage: ready to export" in out and ": none yet" in out
    assert "--template <template>" in out  # no saved choices to fill in from

    _export(tmp_path)
    (folder / "cover.pdf").unlink()
    out = _status(tmp_path, capsys)
    assert "Stage: ready to export" in out and ": none yet" in out
