"""The database engine. The schema itself lives with the gateway in adapters/persistence."""

from __future__ import annotations

from typing import Any

from sqlalchemy import Engine, create_engine, event

from doseframe_hospital.adapters.persistence.tables import metadata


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

    metadata.create_all(engine)
    return engine
