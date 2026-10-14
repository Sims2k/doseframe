"""The database engine. The schema itself lives with the gateway in adapters/persistence."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, create_engine, event, inspect

from doseframe_hospital.adapters.persistence.tables import metadata

SCHEMA_VERSION = 1
"""Raise this with every change to the tables. There are no migrations yet."""

# ponytail: version check instead of migrations; add Alembic once real protocol data must survive.


class SchemaMismatchError(RuntimeError):
    """The database file was made by another version of the app."""


def create_database(url: str) -> Engine:
    """An engine with foreign keys on and the schema created. Writes take the lock up front."""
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

    if engine.dialect.name == "sqlite":
        _check_schema_version(engine)
    metadata.create_all(engine)
    return engine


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
