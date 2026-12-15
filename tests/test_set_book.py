"""`set-book` replaces raw SQL for a title or author fix, and keeps the export honest."""

from briefs import add_brief_to_file
from test_status_stages import _db, _export, _fill_lists, _new_book, _status

from puzzlebook.cli import main


def test_set_book_changes_the_names_and_nothing_else(tmp_path, capsys):
    _new_book(tmp_path)
    command = [*_db(tmp_path), "set-book", "--book", "garden"]

    assert main([*command, "--author", "  B. Writer  "]) == 0
    assert "author 'B. Writer'" in capsys.readouterr().out
    assert main([*command, "--title", "Kitchen Garden Word Search"]) == 0
    out = capsys.readouterr().out
    assert "title 'Kitchen Garden Word Search'" in out and "author 'B. Writer'" in out


def test_set_book_needs_something_to_change_and_refuses_blanks(tmp_path, capsys):
    _new_book(tmp_path)
    command = [*_db(tmp_path), "set-book", "--book", "garden"]

    assert main(command) == 1
    assert "Give --title, --author or both" in capsys.readouterr().err
    assert main([*command, "--title", "   "]) == 1
    assert "cannot be empty" in capsys.readouterr().err
    assert main([*_db(tmp_path), "set-book", "--book", "nope", "--title", "X"]) == 1


def test_a_changed_author_makes_the_export_out_of_date(tmp_path, capsys):
    _new_book(tmp_path)
    add_brief_to_file(tmp_path / "t.db", "garden")
    _fill_lists(tmp_path)
    _export(tmp_path)
    assert ": current" in _status(tmp_path, capsys)

    assert main([*_db(tmp_path), "set-book", "--book", "garden", "--author", "B. Writer"]) == 0
    out = _status(tmp_path, capsys)
    assert "Stage: ready to export" in out and ": out of date" in out


def test_a_submitted_book_is_refused(tmp_path, capsys):
    _new_book(tmp_path)
    assert main([*_db(tmp_path), "mark-published", "--book", "garden"]) == 0
    capsys.readouterr()

    assert main([*_db(tmp_path), "set-book", "--book", "garden", "--title", "New"]) == 1
    assert "recorded as submitted" in capsys.readouterr().err
