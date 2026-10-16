"""AT-11: case values are never logged, stored, or put in a URL (spec Section 9.6)."""

from __future__ import annotations

import logging
from pathlib import Path

import pytest
from app_support import qty, version_for
from fastapi.testclient import TestClient

MARKERS = ["2.4321", "0.0213579", "0.0987", "3.7654"]


def test_case_values_leave_no_trace(
    client: TestClient, db_path: Path, caplog: pytest.LogCaptureFixture
) -> None:
    vid = version_for(client, "Adrenalin", "2")
    urls: list[str] = []
    caplog.set_level(logging.DEBUG)

    def post(path: str, body: dict[str, object]) -> None:
        urls.append(path)
        client.post(path, json=body)

    weight, dose, rate = (
        qty(MARKERS[0], "kg"),
        qty(MARKERS[1], "µg/kg/min"),
        qty(MARKERS[2], "ml/h"),
    )
    medication_id = client.get("/api/medications").json()[0]["id"]
    post("/api/protocol-matches", {"medication_id": medication_id, "weight": weight})
    post("/api/calculations", {"version_id": vid, "weight": weight, "dose": dose, "setting": rate})
    post(
        "/api/calculations", {"version_id": vid, "weight": weight, "dose": qty(MARKERS[1], "mg/kg")}
    )
    post(
        "/api/calculations",
        {"version_id": vid, "weight": {"value": 2.4321, "unit": "kg"}, "dose": dose},
    )
    post(
        "/api/reverse-checks",
        {
            "version_id": vid,
            "weight": weight,
            "rate": rate,
            "running_for": qty(MARKERS[3], "h"),
            "request_id": "r-1",
        },
    )

    logged = "\n".join(record.getMessage() for record in caplog.records)
    stored = db_path.read_bytes()
    for marker in MARKERS:
        assert marker not in logged
        assert marker.encode() not in stored
        assert all(marker not in url for url in urls)


def test_unexpected_errors_do_not_echo_data(
    client: TestClient, caplog: pytest.LogCaptureFixture, monkeypatch: pytest.MonkeyPatch
) -> None:
    from doseframe import CalculateRateUseCase  # noqa: PLC0415

    def explode(self: object, request: object) -> None:
        raise RuntimeError(f"boom with {MARKERS[0]}")

    monkeypatch.setattr(CalculateRateUseCase, "execute", explode)
    vid = version_for(client, "Adrenalin", "2")
    caplog.set_level(logging.DEBUG)
    response = client.post(
        "/api/calculations",
        json={"version_id": vid, "weight": qty(MARKERS[0], "kg"), "dose": qty("1", "µg/kg/min")},
    )
    assert response.status_code == 500
    assert MARKERS[0] not in response.text
    assert MARKERS[0] not in "\n".join(r.getMessage() for r in caplog.records)
    assert "RuntimeError" in caplog.text
