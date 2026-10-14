"""The command line, the settings, and the seed loader."""

from __future__ import annotations

from pathlib import Path

import pytest

from doseframe_hospital.infrastructure import cli
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.database import SchemaMismatchError, create_database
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
    assert "loaded 4 fictitious protocols" in capsys.readouterr().out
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
        assert conn.exec_driver_sql("PRAGMA user_version").scalar() == 1
        conn.exec_driver_sql("PRAGMA user_version = 0")
        conn.commit()
    engine.dispose()
    with pytest.raises(SchemaMismatchError, match="seed"):
        create_database(url)
    assert create_database(f"sqlite:///{tmp_path / 'new.sqlite3'}") is not None
