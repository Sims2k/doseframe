"""The command line, the settings, and the seed loader."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import create_engine

from doseframe_hospital.infrastructure import cli
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.database import (
    SCHEMA_VERSION,
    SchemaMismatchError,
    create_database,
    reset_disposable,
)
from doseframe_hospital.infrastructure.settings import Settings, SystemClock
from doseframe_hospital.seed.loader import load_seed


def test_settings_from_env() -> None:
    settings = Settings.from_env(
        {
            "DOSEFRAME_DATABASE_URL": "sqlite:///x.db",
            "DOSEFRAME_SECRET_KEY": "k",
            "DOSEFRAME_WARD_ACCESS_TOKEN": "",
            "DOSEFRAME_CORS_ORIGINS": "https://a.example, https://b.example",
            "DOSEFRAME_SECURE_COOKIES": "true",
        }
    )
    assert settings.database_url == "sqlite:///x.db"
    assert settings.ward_access_token is None
    assert settings.cors_origins == ("https://a.example", "https://b.example")
    assert settings.secure_cookies
    assert Settings.from_env({}).cors_origins == ("http://localhost:3000",)


def test_system_clock() -> None:
    clock = SystemClock("Europe/Berlin")
    assert clock.now().tzinfo is not None
    assert clock.today().year >= 2026


def test_seed_runs_once(container: DoseframeContainer) -> None:
    assert load_seed(container).startswith("the database already holds")


def test_cli_seed_and_create_user(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    monkeypatch.setenv("DOSEFRAME_DATABASE_URL", f"sqlite:///{tmp_path / 'cli.db'}")
    assert cli.main(["seed"]) == 0
    assert "loaded 25 fictitious protocols" in capsys.readouterr().out
    monkeypatch.setenv("DOSEFRAME_NEW_PASSWORD", "a-long-enough-password")
    assert (
        cli.main(
            ["create-user", "--username", "lead", "--display-name", "Lead", "--roles", "admin"]
        )
        == 0
    )
    assert "created lead" in capsys.readouterr().out
    unknown = ["create-user", "--username", "x", "--display-name", "X", "--roles", "god"]
    assert cli.main(unknown) == 2
    assert "unknown role" in capsys.readouterr().err


def test_cli_serve(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[dict[str, object]] = []
    import uvicorn  # noqa: PLC0415

    monkeypatch.setattr(uvicorn, "run", lambda *a, **k: calls.append(k))
    assert cli.main(["serve", "--port", "8123"]) == 0
    assert calls[0]["port"] == 8123
    assert calls[0]["factory"] is True
    assert calls[0]["access_log"] is False  # the app's own log leaves out address and query


def test_an_old_database_is_refused(tmp_path: Path) -> None:
    url = f"sqlite:///{tmp_path / 'old.sqlite3'}"
    engine = create_database(url)
    with engine.connect() as conn:
        assert conn.exec_driver_sql("PRAGMA user_version").scalar() == SCHEMA_VERSION
        conn.exec_driver_sql("PRAGMA user_version = 0")
        conn.commit()
    engine.dispose()
    with pytest.raises(SchemaMismatchError, match="seed"):
        create_database(url)
    assert create_database(f"sqlite:///{tmp_path / 'new.sqlite3'}") is not None


def _make_old(path: Path, version: int) -> str:
    url = f"sqlite:///{path}"
    engine = create_database(url)
    with engine.begin() as conn:
        conn.exec_driver_sql("INSERT INTO app_meta (key, value) VALUES ('marker', 'old')")
        conn.exec_driver_sql(f"PRAGMA user_version = {version}")
    engine.dispose()
    return url


def test_disposable_resets_an_older_schema(tmp_path: Path) -> None:
    url = _make_old(tmp_path / "db.sqlite3", 1)
    engine = create_database(url, disposable=True)
    try:
        with engine.connect() as conn:
            assert conn.exec_driver_sql("PRAGMA user_version").scalar() == SCHEMA_VERSION
            assert conn.exec_driver_sql("SELECT count(*) FROM app_meta").scalar() == 0
            assert conn.exec_driver_sql("PRAGMA foreign_keys").scalar() == 1
    finally:
        engine.dispose()


def test_not_disposable_keeps_data_and_refuses(tmp_path: Path) -> None:
    url = _make_old(tmp_path / "db.sqlite3", 1)
    with pytest.raises(SchemaMismatchError):
        create_database(url)
    engine = create_engine(url)
    try:
        with engine.connect() as conn:
            marker = conn.exec_driver_sql("SELECT value FROM app_meta WHERE key='marker'").scalar()
        assert marker == "old"
    finally:
        engine.dispose()


def test_a_newer_schema_is_always_refused(tmp_path: Path) -> None:
    url = _make_old(tmp_path / "db.sqlite3", SCHEMA_VERSION + 1)
    with pytest.raises(SchemaMismatchError):
        create_database(url, disposable=True)
    assert (tmp_path / "db.sqlite3").exists()


def test_reset_refuses_a_memory_database() -> None:
    with pytest.raises(ValueError, match="only a SQLite file"):
        reset_disposable("sqlite://")


def test_settings_read_the_disposable_flag() -> None:
    on = Settings.from_env({"DOSEFRAME_DISPOSABLE_DATABASE": "true", "DOSEFRAME_SECRET_KEY": "x"})
    assert on.disposable_database
    assert not Settings.from_env({"DOSEFRAME_SECRET_KEY": "x"}).disposable_database
