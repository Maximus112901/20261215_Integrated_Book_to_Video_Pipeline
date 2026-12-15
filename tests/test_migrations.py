import sqlite3
from datetime import datetime
from pathlib import Path

import pytest
from sqlalchemy import text

from puzzlebook.core import migrations
from puzzlebook.core.db import SCHEMA_VERSION, open_db

V1_SCHEMA = Path(__file__).parent / "fixtures" / "v1_schema.sql"


def make_v1(path: Path) -> None:
    """A real v1 file: the schema dumped from the v1 build, with one book, list and event."""
    connection = sqlite3.connect(path)
    connection.executescript(V1_SCHEMA.read_text(encoding="utf-8"))
    connection.executescript(
        """
        INSERT INTO book VALUES (1,'b','T','A','Camping',1,80,15,0,'2026-11-18 00:00:00');
        INSERT INTO contentitem VALUES (1,1,'wordlist','text',1,'Tents','tents','["TENT"]');
        INSERT INTO provenanceevent (id, content_item_id, source, created_at)
            VALUES (1,1,'llm','2026-11-18 00:00:00');
        """
    )
    connection.commit()
    connection.close()


def schema_of(path: Path) -> dict[str, list]:
    connection = sqlite3.connect(path)
    tables = [
        name
        for (name,) in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
        )
    ]
    shape = {
        table: sorted(
            (row[1], row[2], row[3], row[4])  # name, type, notnull, default
            for row in connection.execute(f"PRAGMA table_info({table})")
        )
        for table in tables
    }
    triggers = connection.execute("SELECT name FROM sqlite_master WHERE type='trigger'")
    shape["triggers"] = sorted(name for (name,) in triggers)
    connection.close()
    return shape


def user_version(path: Path) -> int:
    connection = sqlite3.connect(path)
    try:
        return connection.execute("PRAGMA user_version").fetchone()[0]
    finally:
        connection.close()


def test_v1_file_is_upgraded_and_keeps_its_rows(tmp_path):
    path = tmp_path / "t.db"
    make_v1(path)
    open_db(path).dispose()
    assert user_version(path) == SCHEMA_VERSION == 6
    connection = sqlite3.connect(path)
    assert connection.execute("SELECT story_pack FROM book").fetchall() == [(None,)]
    assert connection.execute("SELECT subtheme, subtheme_event_id FROM contentitem").fetchall() == [
        ("Tents", None)
    ]
    assert connection.execute("SELECT niche_id FROM book").fetchall() == [(None,)]
    assert connection.execute("SELECT source FROM provenanceevent").fetchall() == [("llm",)]


def test_upgraded_file_matches_a_fresh_current_file(tmp_path):
    make_v1(tmp_path / "old.db")
    open_db(tmp_path / "old.db").dispose()
    open_db(tmp_path / "new.db").dispose()
    assert schema_of(tmp_path / "old.db") == schema_of(tmp_path / "new.db")


def test_backup_is_written_and_holds_the_v1_file(tmp_path):
    path = tmp_path / "t.db"
    make_v1(path)
    open_db(path).dispose()
    copies = list((tmp_path / "backups").glob("t-v1-*.db"))
    assert len(copies) == 1
    assert user_version(copies[0]) == 1


def test_backup_never_overwrites(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    make_v1(path)

    class FrozenClock:
        @staticmethod
        def now():
            return datetime(2026, 11, 18, 12, 0, 0)

    monkeypatch.setattr(migrations, "datetime", FrozenClock)
    first = migrations.backup(path, 1)
    first_bytes = first.read_bytes()
    with pytest.raises(FileExistsError):  # same second, same name
        migrations.backup(path, 1)
    assert first.read_bytes() == first_bytes


def test_step_that_fails_halfway_leaves_the_file_as_it_was(tmp_path, monkeypatch):
    path = tmp_path / "t.db"
    make_v1(path)
    before = path.read_bytes()
    broken = [*migrations.STEPS[1], "CREATE TABLE nameevent (id INTEGER)"]  # fails: exists
    monkeypatch.setitem(migrations.STEPS, 1, broken)
    with pytest.raises(RuntimeError, match="is unchanged"):
        open_db(path)
    assert path.read_bytes() == before
    assert user_version(path) == 1
    assert schema_of(path) == schema_of_v1(tmp_path)


def schema_of_v1(tmp_path: Path) -> dict[str, list]:
    reference = tmp_path / "ref.db"
    make_v1(reference)
    return schema_of(reference)


def test_newer_or_unknown_version_is_refused_untouched(tmp_path):
    path = tmp_path / "t.db"
    make_v1(path)
    connection = sqlite3.connect(path)
    connection.execute("PRAGMA user_version = 7")
    connection.close()
    before = path.read_bytes()
    with pytest.raises(ValueError, match="schema version 7"):
        open_db(path)
    assert path.read_bytes() == before
    assert not (tmp_path / "backups").exists()


def test_nameevent_log_is_append_only(tmp_path):
    engine = open_db(tmp_path / "t.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO nameevent (id, kind, source, names, created_at) "
                "VALUES (1, 'subthemes', 'llm', '[]', '2026-11-18 00:00:00')"
            )
        )
    for statement in ("UPDATE nameevent SET kind = 'x'", "DELETE FROM nameevent"):
        with pytest.raises(Exception, match="append-only"), engine.begin() as connection:
            connection.execute(text(statement))


def test_publishevent_log_is_append_only(tmp_path):
    engine = open_db(tmp_path / "t.db")
    with engine.begin() as connection:
        connection.execute(
            text(
                "INSERT INTO book (id, slug, title, author, theme, seed, page_count,"
                " grid_size, human_only, created_at)"
                " VALUES (1,'b','T','A','X',1,80,15,0,'2026-11-18 00:00:00')"
            )
        )
        connection.execute(
            text(
                "INSERT INTO publishevent (id, book_id, format, published_on, created_at) "
                "VALUES (1, 1, 'paperback', '2026-11-19', '2026-11-19 00:00:00')"
            )
        )
    for statement in ("UPDATE publishevent SET format = 'x'", "DELETE FROM publishevent"):
        with pytest.raises(Exception, match="append-only"), engine.begin() as connection:
            connection.execute(text(statement))
