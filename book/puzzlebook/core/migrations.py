"""Upgrades an older database file in place (ADR 0011).

Each step is a list of SQL statements keyed by the version it starts from. A step only adds: it
never changes or drops an existing column, so the evidence log behind the disclosure is untouched.
The DDL is written out here and not read from the models, so a later model change cannot rewrite
what an old step did.
"""

import sqlite3
from datetime import datetime
from pathlib import Path


def append_only_triggers(table: str, prefix: str) -> list[str]:
    """The log is the evidence behind the AI disclosure, so the database refuses to change it."""
    return [
        f"""CREATE TRIGGER IF NOT EXISTS {prefix}_no_{action.lower()}
        BEFORE {action} ON {table}
        BEGIN SELECT RAISE(ABORT, '{table} log is append-only'); END"""
        for action in ("UPDATE", "DELETE")
    ]


_STEP_1_TO_2 = [
    """CREATE TABLE nameevent (
        id INTEGER NOT NULL PRIMARY KEY,
        kind VARCHAR NOT NULL,
        book_id INTEGER REFERENCES book (id),
        source VARCHAR NOT NULL,
        model VARCHAR,
        template_id VARCHAR,
        template_hash VARCHAR,
        prompt_hash VARCHAR,
        prompt VARCHAR,
        raw_reply VARCHAR,
        names JSON,
        diff JSON,
        created_at DATETIME NOT NULL
    )""",
    "CREATE INDEX ix_nameevent_book_id ON nameevent (book_id)",
    *append_only_triggers("nameevent", "nameevent"),
    """CREATE TABLE niche (
        id INTEGER NOT NULL PRIMARY KEY,
        keyword VARCHAR NOT NULL,
        keyword_key VARCHAR NOT NULL UNIQUE,
        puzzle_type VARCHAR NOT NULL,
        related_term_a VARCHAR,
        related_term_b VARCHAR,
        status VARCHAR NOT NULL,
        first_event_id INTEGER,
        book_searches INTEGER,
        book_grade VARCHAR,
        amazon_result_count INTEGER,
        signals JSON,
        created_at DATETIME NOT NULL,
        CONSTRAINT fk_niche_first_event FOREIGN KEY (first_event_id) REFERENCES nameevent (id)
    )""",
    # SQLite allows ADD COLUMN with REFERENCES only when the default is NULL (REFERENCES.md [13]).
    "ALTER TABLE book ADD COLUMN niche_id INTEGER REFERENCES niche (id)",
    "ALTER TABLE contentitem ADD COLUMN subtheme_event_id INTEGER REFERENCES nameevent (id)",
]

_STEP_2_TO_3 = [
    """CREATE TABLE researchbrief (
        id INTEGER NOT NULL PRIMARY KEY,
        book_id INTEGER NOT NULL REFERENCES book (id),
        queries JSON,
        sources JSON,
        accessed_on VARCHAR NOT NULL,
        vocabulary JSON,
        model VARCHAR,
        created_at DATETIME NOT NULL
    )""",
    "CREATE INDEX ix_researchbrief_book_id ON researchbrief (book_id)",
    *append_only_triggers("researchbrief", "researchbrief"),
]

_STEP_3_TO_4 = [
    """CREATE TABLE publishevent (
        id INTEGER NOT NULL PRIMARY KEY,
        book_id INTEGER NOT NULL REFERENCES book (id),
        format VARCHAR NOT NULL,
        published_on DATE NOT NULL,
        asin VARCHAR,
        created_at DATETIME NOT NULL
    )""",
    "CREATE INDEX ix_publishevent_book_id ON publishevent (book_id)",
    *append_only_triggers("publishevent", "publishevent"),
]

_STEP_4_TO_5 = [
    # Nullable, no default, no foreign key: SQLite adds it without rewriting the table (ADR 0019).
    "ALTER TABLE book ADD COLUMN story_pack VARCHAR",
]

_STEP_5_TO_6 = [
    # A NULL trim means the [layout] default, so every older book builds as before (ADR 0035).
    "ALTER TABLE book ADD COLUMN trim VARCHAR",
    "ALTER TABLE book ADD COLUMN large_print BOOLEAN NOT NULL DEFAULT 0",
]

STEPS: dict[int, list[str]] = {
    1: _STEP_1_TO_2,
    2: _STEP_2_TO_3,
    3: _STEP_3_TO_4,
    4: _STEP_4_TO_5,
    5: _STEP_5_TO_6,
}


def _read_version(path: Path) -> tuple[int, bool]:
    """(user_version, file has any table). Opens read-only so nothing is touched."""
    connection = sqlite3.connect(f"{path.resolve().as_uri()}?mode=ro", uri=True)
    try:
        version = connection.execute("PRAGMA user_version").fetchone()[0]
        has_tables = connection.execute("SELECT count(*) FROM sqlite_master").fetchone()[0] > 0
    finally:
        connection.close()
    return version, has_tables


def copy_database(source: Path, target: Path) -> str:
    """Copy with SQLite's online backup, the source opened read-only; returns the copy's
    integrity verdict, "ok" when it is sound."""
    reading = sqlite3.connect(f"{source.resolve().as_uri()}?mode=ro", uri=True)
    writing = sqlite3.connect(target)
    try:
        reading.backup(writing)
        return writing.execute("PRAGMA integrity_check").fetchone()[0]
    finally:
        writing.close()
        reading.close()


def backup(path: Path, version: int) -> Path:
    """Copy with SQLite's online backup into backups/ beside the file; never overwrites."""
    folder = path.parent / "backups"
    folder.mkdir(parents=True, exist_ok=True)
    target = folder / f"{path.stem}-v{version}-{datetime.now():%Y%m%d-%H%M%S}.db"
    if target.exists():
        raise FileExistsError(f"{target} already exists; wait a second and open the app again")
    verdict = copy_database(path, target)
    if verdict != "ok":
        raise RuntimeError(f"The backup {target} failed its integrity check: {verdict}")
    return target


def upgrade_file(path: Path, target_version: int) -> None:
    """Bring an existing file up to `target_version`. A new file, or one already there, is left
    alone; a newer or unknown version is refused, as before."""
    version, has_tables = _read_version(path)
    if version == target_version or (version == 0 and not has_tables):
        return
    if version > target_version or version not in STEPS:
        raise ValueError(
            f"{path} has schema version {version}; this build expects {target_version}"
        )
    copy = backup(path, version)
    # Autocommit mode plus an explicit BEGIN: Python's driver would otherwise commit before DDL
    # on some versions, and a half-upgraded file is the one outcome this must not produce.
    connection = sqlite3.connect(path, isolation_level=None)
    try:
        while version < target_version:
            connection.execute("PRAGMA foreign_keys=OFF")  # off for the step, checked before commit
            connection.execute("BEGIN IMMEDIATE")
            started_at = version
            try:
                for statement in STEPS[version]:
                    connection.execute(statement)
                if connection.execute("PRAGMA foreign_key_check").fetchall():
                    raise RuntimeError("foreign_key_check found rows after the upgrade step")
                connection.execute(f"PRAGMA user_version = {started_at + 1}")
                connection.execute("COMMIT")
                version = started_at + 1
            except Exception as error:
                connection.execute("ROLLBACK")
                raise RuntimeError(
                    f"Upgrading {path} from version {started_at} failed ({error}); "
                    f"the file is unchanged and a copy is at {copy}"
                ) from error
    finally:
        connection.close()
