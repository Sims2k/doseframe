"""The database engine. The schema itself lives with the gateway in adapters/persistence."""

from __future__ import annotations

from pathlib import Path
from typing import Any

from sqlalchemy import Engine, create_engine, event, inspect, make_url

from doseframe_hospital.adapters.persistence.tables import metadata

SCHEMA_VERSION = 2
"""Raise this with every change to the tables. There are no migrations yet."""

# ponytail: version check instead of migrations; add Alembic once real protocol data must survive.


class SchemaMismatchError(RuntimeError):
    """The database file was made by another version of the app."""


def create_database(url: str, *, disposable: bool = False) -> Engine:
    """An engine with foreign keys on and the schema created; see the reset rule (P-15)."""
    engine = _engine(url)
    if engine.dialect.name == "sqlite":
        found = _stored_version(engine)
        if found is not None and found < SCHEMA_VERSION and disposable and _is_file(engine):
            engine.dispose()
            # ponytail: disposable test data only (V2-15); migrations replace this
            reset_disposable(url)
            engine = _engine(url)
        _check_schema_version(engine)
    metadata.create_all(engine)
    return engine


def reset_disposable(url: str) -> None:
    """Delete the SQLite file behind `url`. Anything other than a SQLite file is refused."""
    parsed = make_url(url)
    if parsed.get_backend_name() != "sqlite" or parsed.database in (None, "", ":memory:"):
        raise ValueError(f"refusing to reset {url!r}: only a SQLite file can be reset")
    Path(parsed.database).unlink(missing_ok=True)


def _engine(url: str) -> Engine:
    """The engine; SQLite gets foreign keys on and writes that take the lock up front."""
    engine = create_engine(url)
    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _connect(dbapi_connection: Any, _record: Any) -> None:
            dbapi_connection.isolation_level = None  # transactions are begun explicitly below
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()

        @event.listens_for(engine, "begin")
        def _begin(conn: Any) -> None:
            conn.exec_driver_sql("BEGIN IMMEDIATE")

    return engine


def _stored_version(engine: Engine) -> int | None:
    """The stored schema version, or None for a database without tables."""
    with engine.connect() as conn:
        if not inspect(conn).get_table_names():
            return None
        return conn.exec_driver_sql("PRAGMA user_version").scalar()


def _is_file(engine: Engine) -> bool:
    return engine.url.database not in (None, "", ":memory:")


def _check_schema_version(engine: Engine) -> None:
    """A new file gets the current version; an existing file must already have it."""
    with engine.connect() as conn:
        found = conn.exec_driver_sql("PRAGMA user_version").scalar()
        if not inspect(conn).get_table_names():
            conn.exec_driver_sql(f"PRAGMA user_version = {SCHEMA_VERSION}")
            conn.commit()
            return
    if found != SCHEMA_VERSION:
        raise SchemaMismatchError(
            f"the database has schema version {found}, this app needs {SCHEMA_VERSION}: "
            "delete the database file and run `doseframe-hospital seed` again"
        )
