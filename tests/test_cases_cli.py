"""The case commands and the `status` stages for a story book (ADR 0019)."""

import pytest
from story_fixtures import finale_reply, make_book, mystery_reply, write_reply

from puzzlebook.cli import main

WRITER = ["--chatbot", "Claude Code (test)"]


def run(tmp_path, *arguments) -> int:
    return main(["--db", str(tmp_path / "t.db"), *arguments])


def status(tmp_path, capsys) -> str:
    capsys.readouterr()
    assert run(tmp_path, "status", "--book", "cruise", "--out", str(tmp_path / "out")) == 0
    return capsys.readouterr().out


def test_a_story_book_walks_from_cases_needed_to_ready_to_export(tmp_path, capsys):
    make_book(tmp_path)
    assert "Stage: ready to export" in status(tmp_path, capsys)  # a plain book, no pack yet

    assert run(tmp_path, "set-story", "--book", "cruise", "--pack", "cruise.v1") == 0
    out = status(tmp_path, capsys)
    assert "Stage: cases needed" in out
    assert "Next: case-prompt --book cruise --part 0" in out
    assert "Story pack: cruise.v1; cases saved: 0 of 3" in out

    finale = write_reply(tmp_path, "finale.json", finale_reply())
    save = ["save-cases", "--book", "cruise", *WRITER]
    assert run(tmp_path, *save, "--part", "finale", "--file", str(finale)) == 0
    assert "Next: case-prompt --book cruise --part 1" in status(tmp_path, capsys)

    mystery = write_reply(tmp_path, "mystery.json", mystery_reply())
    assert run(tmp_path, *save, "--part", "1", "--file", str(mystery)) == 0
    assert "Next: case-prompt --book cruise --part 2" in status(tmp_path, capsys)

    second = write_reply(tmp_path, "second.json", mystery_reply(port="Rome", seed=5))
    assert run(tmp_path, *save, "--part", "2", "--file", str(second)) == 0
    out = status(tmp_path, capsys)
    assert "Stage: ready to export" in out and "cases saved: 3 of 3" in out


def test_case_prompt_prints_the_prompt_and_check_cases_saves_nothing(tmp_path, capsys):
    make_book(tmp_path)
    run(tmp_path, "set-story", "--book", "cruise", "--pack", "cruise.v1")
    capsys.readouterr()
    assert run(tmp_path, "case-prompt", "--book", "cruise", "--part", "0") == 0
    captured = capsys.readouterr()
    assert "exactly 20 letters" in captured.out and "cases-finale.v1" in captured.err

    good = write_reply(tmp_path, "good.json", finale_reply())
    assert run(tmp_path, "check-cases", "--book", "cruise", "--part", "0", "--file", str(good)) == 0
    assert "Checked: Finale passes" in capsys.readouterr().out
    assert "cases saved: 0 of 3" in status(tmp_path, capsys)


def test_a_bad_reply_prints_each_problem_and_exits_non_zero(tmp_path, capsys):
    make_book(tmp_path)
    run(tmp_path, "set-story", "--book", "cruise", "--pack", "cruise.v1")
    bad = write_reply(tmp_path, "bad.json", finale_reply("SHORT"))
    capsys.readouterr()
    arguments = ["save-cases", "--book", "cruise", *WRITER, "--part", "0", "--file", str(bad)]
    assert run(tmp_path, *arguments) == 1
    out = capsys.readouterr().out
    assert "Problem: the phrase has 5 letters; it needs exactly 20" in out
    assert "Nothing saved: Finale" in out


def test_set_story_notes_names_saved_before_a_pack_with_a_setting(tmp_path, capsys):
    make_book(tmp_path)  # its 20 lists are saved, so sub-theme names already exist
    capsys.readouterr()
    assert run(tmp_path, "set-story", "--book", "cruise", "--pack", "cruise.v2") == 0
    assert "sub-theme names were saved before the story pack" in capsys.readouterr().out
    # cruise.v1 has no setting, so the names cannot be out of line with it.
    assert run(tmp_path, "set-story", "--book", "cruise", "--pack", "cruise.v1") == 0
    assert "Note:" not in capsys.readouterr().out


def test_set_story_before_any_names_prints_no_note(tmp_path, capsys):
    new = ["new-book", "--slug", "bare", "--title", "T", "--author", "A", "--theme", "Cruise"]
    assert run(tmp_path, *new, "--seed", "1", "--puzzles", "20") == 0
    capsys.readouterr()
    assert run(tmp_path, "set-story", "--book", "bare", "--pack", "cruise.v2") == 0
    assert "Note:" not in capsys.readouterr().out


def test_set_story_refuses_a_human_only_book_and_an_unknown_pack(tmp_path, capsys):
    make_book(tmp_path, "--human-only")
    capsys.readouterr()
    assert run(tmp_path, "set-story", "--book", "cruise", "--pack", "cruise.v1") == 1
    assert "human-only" in capsys.readouterr().err
    assert run(tmp_path, "set-story", "--book", "cruise", "--pack", "nope.v1") == 1
    assert "No story pack" in capsys.readouterr().err


def test_part_must_be_finale_or_a_number(tmp_path):
    make_book(tmp_path)
    with pytest.raises(SystemExit):
        run(tmp_path, "case-prompt", "--book", "cruise", "--part", "x")
