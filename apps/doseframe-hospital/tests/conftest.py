"""A seeded app on a temporary SQLite file, with a clock the tests control."""

from __future__ import annotations

from collections.abc import Iterator
from pathlib import Path

import pytest
from app_support import FakeClock
from fastapi import FastAPI
from fastapi.testclient import TestClient

from doseframe_hospital.infrastructure.app import create_app
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.settings import Settings
from doseframe_hospital.seed.loader import load_seed


@pytest.fixture
def clock() -> FakeClock:
    return FakeClock()


@pytest.fixture
def db_path(tmp_path: Path) -> Path:
    return tmp_path / "doseframe.sqlite3"


@pytest.fixture
def settings(db_path: Path) -> Settings:
    return Settings(database_url=f"sqlite:///{db_path}", secret_key="test-secret")


@pytest.fixture
def app(settings: Settings, clock: FakeClock) -> FastAPI:
    app = create_app(settings, clock)
    load_seed(app.state.container)
    return app


@pytest.fixture
def container(app: FastAPI) -> DoseframeContainer:
    return app.state.container


@pytest.fixture
def client(app: FastAPI) -> Iterator[TestClient]:
    with TestClient(app) as c:
        yield c
