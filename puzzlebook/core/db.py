"""Opens the SQLite file. Creates the schema once and guards the provenance log."""

from pathlib import Path

from sqlalchemy import Engine, event, text
from sqlmodel import SQLModel, create_engine

import puzzlebook.core.models  # noqa: F401  (importing registers the tables)
from puzzlebook.core.migrations import append_only_triggers, upgrade_file

SCHEMA_VERSION = 6

_APPEND_ONLY = [
    *append_only_triggers("provenanceevent", "provenance"),
    *append_only_triggers("nameevent", "nameevent"),
    *append_only_triggers("researchbrief", "researchbrief"),
    *append_only_triggers("publishevent", "publishevent"),
]


def open_db(path: Path) -> Engine:
    """An older file is backed up and upgraded (ADR 0011); a newer or unknown one is refused."""
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        upgrade_file(path, SCHEMA_VERSION)
    engine = create_engine(f"sqlite:///{path}")

    @event.listens_for(engine, "connect")
    def _enforce_foreign_keys(connection, _record):
        connection.execute("PRAGMA foreign_keys=ON")

    with engine.begin() as connection:
        version = connection.execute(text("PRAGMA user_version")).scalar_one()
        has_tables = connection.execute(text("SELECT count(*) FROM sqlite_master")).scalar_one()
        if version == 0 and has_tables == 0:
            SQLModel.metadata.create_all(connection)
            for statement in _APPEND_ONLY:
                connection.execute(text(statement))
            connection.execute(text(f"PRAGMA user_version = {SCHEMA_VERSION}"))
        elif version != SCHEMA_VERSION:
            raise ValueError(
                f"{path} has schema version {version}; this build expects {SCHEMA_VERSION}"
            )
    return engine
