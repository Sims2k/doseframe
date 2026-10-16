"""Helpers for the hospital app tests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

from fastapi.testclient import TestClient

from doseframe import VersionContent
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.seed.loader import seed_data

TODAY = date(2026, 10, 6)
PASSWORDS = {
    "editor": "dev-editor-password",
    "editor2": "dev-editor2-password",
    "approver": "dev-approver-password",
    "admin": "dev-admin-password",
}


@dataclass
class FakeClock:
    current: date = TODAY

    def today(self) -> date:
        return self.current

    def now(self) -> datetime:
        return datetime.combine(self.current, time(9), tzinfo=UTC)

    def advance(self, days: int) -> None:
        self.current += timedelta(days=days)


def login(client: TestClient, username: str) -> dict[str, Any]:
    response = client.post(
        "/api/auth/login", json={"username": username, "password": PASSWORDS[username]}
    )
    assert response.status_code == 200, response.text
    return response.json()


def qty(value: str, unit: str) -> dict[str, str]:
    return {"value": value, "unit": unit}


def adrenaline_like(codec: ContentCodec) -> VersionContent:
    return codec.decode_content(seed_data()["medications"][0]["protocols"][0]["content"])


def medication(client: TestClient, prefix: str) -> str:
    meds = client.get("/api/medications").json()
    return next(m["id"] for m in meds if m["name"].startswith(prefix))


def version_for(client: TestClient, prefix: str, weight: str) -> str:
    body = {"medication_id": medication(client, prefix), "weight": qty(weight, "kg")}
    matches = client.post("/api/protocol-matches", json=body).json()["matches"]
    assert len(matches) == 1
    return matches[0]["version"]["version_id"]


def adrenaline_id(client: TestClient) -> str:
    return medication(client, "Adrenalin")


def calc_body(
    client: TestClient,
    weight: dict[str, str] | None = None,
    dose: dict[str, str] | None = None,
) -> dict[str, Any]:
    """A calculation request for the adrenaline protocol at 2.4 kg and 0.02 µg/kg/min."""
    return {
        "version_id": version_for(client, "Adrenalin", "2.4"),
        "weight": weight or qty("2.4", "kg"),
        "dose": dose or qty("0.02", "µg/kg/min"),
    }
