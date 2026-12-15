"""`factory sync`: the use case with fake projects, and the child processes it starts."""

from pathlib import Path

import pytest

from factory.adapters.console_report import describe
from factory.application.sync_book import sync_book
from factory.domain.sync import ImportOutcome, SyncReport, WriteOutcome
from factory.infrastructure.child_processes import (
    BOOK_HELD_STATUS,
    ChildPackImporter,
    ChildPackWriter,
    ChildResult,
)
from factory.main import main


class FakeWriter:
    def __init__(self, outcome):
        self.outcome, self.calls = outcome, []

    def write(self, slug):
        self.calls.append(slug)
        return self.outcome


class FakeImporter:
    def __init__(self, outcome=ImportOutcome.IMPORTED):
        self.outcome, self.calls = outcome, []

    def import_book(self, slug):
        self.calls.append(slug)
        return self.outcome


def test_a_written_book_is_imported():
    importer = FakeImporter()
    report = sync_book("ghost", FakeWriter(WriteOutcome.WRITTEN), importer)
    assert importer.calls == ["ghost"] and report.exit_status == 0


def test_a_failed_write_stops_the_import():
    importer = FakeImporter()
    report = sync_book("ghost", FakeWriter(WriteOutcome.FAILED), importer)
    assert importer.calls == [] and report.imported is ImportOutcome.SKIPPED
    assert report.exit_status == 1


def test_a_held_case_still_imports_the_good_packs_and_exits_3():
    importer = FakeImporter()
    report = sync_book("ghost", FakeWriter(WriteOutcome.HELD), importer)
    assert importer.calls == ["ghost"] and report.exit_status == 3


def test_a_failed_import_is_a_failure_even_when_a_case_was_held():
    report = SyncReport("ghost", WriteOutcome.HELD, ImportOutcome.FAILED)
    assert report.exit_status == 1


def test_the_report_names_the_exit_status():
    lines = describe(SyncReport("ghost", WriteOutcome.HELD, ImportOutcome.UNCHANGED))
    assert "HELD" in lines[0] and lines[1] == "exit status 3"


@pytest.mark.parametrize(
    ("status", "outcome"),
    [(0, WriteOutcome.WRITTEN), (BOOK_HELD_STATUS, WriteOutcome.HELD), (1, WriteOutcome.FAILED)],
)
def test_the_writer_runs_the_books_command_and_reads_its_status(status, outcome, tmp_path):
    calls = []

    def run(command, folder):
        calls.append((list(command), folder))
        return ChildResult(status, "")

    assert ChildPackWriter(tmp_path, run).write("ghost") == outcome
    assert calls == [
        (
            ["uv", "run", "--directory", "book", "puzzlebook", "video-pack", "--book", "ghost"],
            tmp_path,
        )
    ]


def test_the_importer_picks_the_case_folder_or_the_single_pack(tmp_path):
    importer = ChildPackImporter(tmp_path, lambda *_: ChildResult(0, ""))
    plain = tmp_path / "book" / "out" / "kit"
    plain.mkdir(parents=True)
    assert importer.pack_path("kit") == plain / "video_pack.json"
    (plain / "video_pack").mkdir()
    assert importer.pack_path("kit") == plain / "video_pack"


@pytest.mark.parametrize(
    ("status", "output", "outcome"),
    [
        (0, "imported ghost: 40 files", ImportOutcome.IMPORTED),
        (0, "unchanged ghost: the stored book already has these files", ImportOutcome.UNCHANGED),
        (1, "error: x", ImportOutcome.FAILED),
    ],
)
def test_the_importer_asks_for_sync_and_reads_the_result(status, output, outcome, tmp_path):
    calls = []

    def run(command, folder):
        calls.append(list(command))
        return ChildResult(status, output)

    assert ChildPackImporter(tmp_path, run).import_book("ghost") == outcome
    assert calls[0][:6] == ["uv", "run", "--directory", "video", "kdp_longform", "import-book"]
    assert calls[0][-1] == "--sync"


def test_a_slug_that_is_not_a_slug_is_refused_before_any_command(capsys):
    assert main(["sync", "--book", "../book"]) == 1
    assert "not a book slug" in capsys.readouterr().err


def test_the_command_runs_the_two_steps_in_order(monkeypatch, capsys):
    steps = []
    monkeypatch.setattr("factory.main.ChildPackWriter", lambda root: _Recorder(steps, "write"))
    monkeypatch.setattr("factory.main.ChildPackImporter", lambda root: _Recorder(steps, "import"))
    assert main(["sync", "--book", "ghost_dog"]) == 0
    assert steps == ["write ghost_dog", "import ghost_dog"]
    assert "sync ghost_dog" in capsys.readouterr().out


class _Recorder:
    def __init__(self, steps: list[str], name: str) -> None:
        self._steps, self._name = steps, name

    def write(self, slug):
        self._steps.append(f"{self._name} {slug}")
        return WriteOutcome.WRITTEN

    def import_book(self, slug):
        self._steps.append(f"{self._name} {slug}")
        return ImportOutcome.UNCHANGED


def test_the_root_is_the_repository_root():
    from factory.main import ROOT

    assert (Path(ROOT) / "book" / "config.toml").is_file()
