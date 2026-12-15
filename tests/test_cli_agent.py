"""The commands an agent drives: status, the sub-theme round trip and --quiet output."""

from pathlib import Path

from briefs import add_brief_to_file
from sqlmodel import Session, select

from puzzlebook.cli import main
from puzzlebook.core.db import open_db
from puzzlebook.core.models import NameEvent

REPLIES = Path(__file__).parent / "fixtures" / "replies"
NAMES = Path(__file__).parent / "fixtures" / "names"


def _book(tmp_path, *extra: str, brief: bool = True) -> list[str]:
    db = ["--db", str(tmp_path / "t.db")]
    new = ["new-book", "--slug", "garden", "--title", "Garden Word Search", "--author", "A"]
    assert main([*db, *new, "--theme", "Garden", "--seed", "1", "--puzzles", "2", *extra]) == 0
    if brief:
        add_brief_to_file(tmp_path / "t.db", "garden")
    return db


def _reply(tmp_path, text: str) -> str:
    path = tmp_path / "reply.txt"
    path.write_text(text, encoding="utf-8")
    return str(path)


def _run(capsys, db, *command: str) -> tuple[int, str]:
    capsys.readouterr()  # drop output from earlier steps
    code = main([*db, *command])
    return code, capsys.readouterr().out


def test_status_of_an_empty_book_says_to_ask_for_names(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(capsys, db, "status", "--book", "garden")
    assert code == 0
    # --puzzles 2 gives 8 pages, which hold 3 puzzles (the page total rounds up to an even number).
    assert "Lists saved: 0 of 3 (3 missing)" in out
    assert "Names stored, not yet used: 0; still needed: 3" in out
    assert "export would be refused" in out
    assert "Next: subthemes-prompt --book garden --count 3" in out


def test_status_follows_the_book_from_names_to_a_full_book(tmp_path, capsys):
    db = _book(tmp_path)
    names = str(NAMES / "valid.txt")  # four names; the book needs three lists
    save = ["save-subthemes", "--book", "garden", "--count", "4", "--chatbot", "Bot"]
    assert main([*db, *save, "--file", names]) == 0

    _, out = _run(capsys, db, "status", "--book", "garden")
    assert "Names stored, not yet used: 4; still needed: 0" in out
    # The batch is capped at the lists still missing, not at the per-prompt limit.
    expected = 'Next: prompt --book garden --subtheme "Campfire Foods" --subtheme "Tent Gear"'
    assert f'{expected} --subtheme "Forest Birds"' in out

    paste = [
        "save-reply",
        "--book",
        "garden",
        "--chatbot",
        "Bot",
        "--file",
        str(REPLIES / "valid.txt"),
    ]
    assert main([*db, *paste, "--subtheme", "Fruit", "--subtheme", "Vegetables"]) == 0
    _, out = _run(capsys, db, "status", "--book", "garden")
    assert "Lists saved: 2 of 3 (1 missing)" in out
    assert 'Next: prompt --book garden --subtheme "Campfire Foods"\n' in out

    herbs = "BASIL,THYME,SAGE,MINT,DILL,CHIVES,OREGANO,PARSLEY,FENNEL,SORREL,TARRAGON,LAVENDER"
    typed = ["type-list", "--book", "garden", "--subtheme", "Herbs", "--words"]
    assert main([*db, *typed, herbs + ",ROSEMARY,CORIANDER,MARJORAM"]) == 0
    # A full book reads the export folder, so it points at a scratch one, never the real out/.
    _, out = _run(capsys, db, "status", "--book", "garden", "--out", str(tmp_path / "out"))
    assert "Lists saved: 3 of 3 (0 missing)" in out
    assert "export would pass this check" in out
    assert "Stage: ready to export" in out
    assert "Next: export --book garden --template <template>" in out


def test_status_of_a_human_only_book_names_the_typed_door(tmp_path, capsys):
    db = _book(tmp_path, "--human-only")
    _, out = _run(capsys, db, "status", "--book", "garden")
    assert "human-only, no prompts" in out
    assert "Next: type-list" in out


def test_subthemes_prompt_holds_the_theme_and_count_only(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(capsys, db, "subthemes-prompt", "--book", "garden", "--count", "5")
    assert code == 0
    assert "Garden" in out and "5" in out
    assert "Garden Word Search" not in out  # the title, like the author, never reaches a prompt


def test_subthemes_prompt_is_refused_for_a_human_only_book(tmp_path, capsys):
    db = _book(tmp_path, "--human-only")
    code = main([*db, "subthemes-prompt", "--book", "garden", "--count", "2"])
    assert code == 1
    assert "human-only" in capsys.readouterr().err


def test_check_subthemes_saves_nothing(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(
        capsys, db, "check-subthemes", "--book", "garden", "--count", "4",
        "--file", str(NAMES / "valid.txt"),
    )  # fmt: skip
    assert code == 0
    assert "Pass: Campfire Foods, Tent Gear, Forest Birds, Night Sky" in out
    _, out = _run(capsys, db, "status", "--book", "garden")
    assert "Names stored, not yet used: 0" in out


def test_check_subthemes_quiet_still_shows_every_problem(tmp_path, capsys):
    db = _book(tmp_path)
    reply = _reply(tmp_path, '{"subthemes": ["Tent Gear", "Tent Gear", "Bad!Name"]}')
    code, out = _run(
        capsys,
        db,
        "check-subthemes",
        "--book",
        "garden",
        "--count",
        "4",
        "--file",
        reply,
        "--quiet",
    )
    assert code == 1
    assert "Problem: Tent Gear: appears twice in the reply" in out
    assert "Problem: Bad!Name:" in out
    assert "Checked: 1 pass, 2 problems" in out
    assert "Pass:" not in out  # quiet leaves out what a success repeats back


def test_save_subthemes_keeps_the_names_that_pass_and_records_llm(tmp_path, capsys):
    db = _book(tmp_path)
    reply = _reply(tmp_path, '{"subthemes": ["Tent Gear", "Bad!Name"]}')
    code, out = _run(
        capsys, db, "save-subthemes", "--book", "garden", "--count", "4",
        "--file", reply, "--chatbot", "Claude Code (claude-sonnet-5-5)",
    )  # fmt: skip
    assert code == 0
    assert "Saved names: Tent Gear" in out
    assert out.count("Bad!Name") == 1  # reported once, as Dropped
    assert "Dropped Bad!Name:" in out
    with Session(open_db(tmp_path / "t.db")) as session:
        event = session.exec(select(NameEvent)).one()
    assert event.source == "llm"  # this door never records a name as human
    assert event.model == "Claude Code (claude-sonnet-5-5)"
    assert event.names == ["Tent Gear"]


def test_save_subthemes_name_option_overrides_the_default(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(
        capsys, db, "save-subthemes", "--book", "garden", "--count", "4",
        "--file", str(NAMES / "valid.txt"), "--chatbot", "Bot", "--name", "Night Sky", "--quiet",
    )  # fmt: skip
    assert code == 0
    assert "Saved 1 names: Night Sky" in out


def test_save_subthemes_refuses_a_broken_reply_and_saves_nothing(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(
        capsys, db, "save-subthemes", "--book", "garden", "--count", "4",
        "--file", str(NAMES / "truncated.txt"), "--chatbot", "Bot",
    )  # fmt: skip
    assert code == 1
    assert "Nothing saved." in out
    with Session(open_db(tmp_path / "t.db")) as session:
        assert session.exec(select(NameEvent)).first() is None


def test_check_reply_quiet_summarises_a_good_reply(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(
        capsys, db, "check-reply", "--book", "garden", "--subtheme", "Fruit",
        "--subtheme", "Vegetables", "--file", str(REPLIES / "valid.txt"), "--quiet",
    )  # fmt: skip
    assert code == 0
    assert "Checked: 2 pass, 0 problems" in out
    assert "APPLE" not in out


def test_check_reply_quiet_still_names_the_problem(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(
        capsys, db, "check-reply", "--book", "garden", "--subtheme", "Fruit",
        "--subtheme", "Vegetables", "--file", str(REPLIES / "off_spec.txt"), "--quiet",
    )  # fmt: skip
    assert code == 1
    assert "Problem:" in out and "SUPERCALIFRAGILISTIC" in out.upper()


def test_save_reply_quiet_is_one_line_and_prints_no_follow_up_prompt(tmp_path, capsys):
    db = _book(tmp_path)
    code, out = _run(
        capsys, db, "save-reply", "--book", "garden", "--chatbot", "Bot", "--subtheme", "Fruit",
        "--subtheme", "Vegetables", "--file", str(REPLIES / "off_spec.txt"), "--quiet",
    )  # fmt: skip
    assert code == 1
    assert "Saved 1 lists: Vegetables" in out
    assert "Not saved: Fruit" in out
    assert "Paste this" not in out
