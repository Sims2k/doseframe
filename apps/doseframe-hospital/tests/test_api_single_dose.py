"""The single-dose endpoint: a divided daily dose over HTTP (AT-20, AT-25, P-06)."""

from __future__ import annotations

import pytest
from app_support import (
    ampicillin_json,
    calc_body,
    medication_of_version,
    publish_through_office,
    qty,
    version_for,
)
from fastapi.testclient import TestClient

from doseframe_hospital.infrastructure.container import DoseframeContainer


@pytest.fixture
def ampicillin(client: TestClient, container: DoseframeContainer) -> str:
    """A published single-dose protocol created through the office, independent of the seed."""
    return publish_through_office(client, container, "Ampicillin test", ampicillin_json(container))


def test_ampicillin_over_http(client: TestClient, ampicillin: str) -> None:  # AT-20
    out = client.post(
        "/api/single-dose-calculations",
        json={
            "version_id": ampicillin,
            "weight": qty("3.2", "kg"),
            "daily_dose": qty("100", "mg/kg/d"),
            "request_id": "s1",
        },
    ).json()
    assert out["status"] == "ok"
    assert out["request_id"] == "s1"
    assert out["rounded"] == {"value": "110", "unit": "mg"}
    assert out["rounded_volume"] == {"value": "1.1", "unit": "ml"}
    assert out["deviation_pct"].startswith("3.1")
    assert out["doses_per_day"] == 3


def test_not_drawable_has_no_numbers(client: TestClient, ampicillin: str) -> None:  # AT-25
    out = client.post(
        "/api/single-dose-calculations",
        json={
            "version_id": ampicillin,
            "weight": qty("0.3", "kg"),
            "daily_dose": qty("0.1", "mg/kg/d"),
        },
    ).json()
    assert out["status"] == "blocked"
    assert "rounded" not in out
    assert not {
        "exact",
        "exact_volume",
        "rounded_volume",
        "deviation_pct",
        "preparation",
        "doses_per_day",
    } & set(out)


def test_warn_only_dose_is_ok_with_findings(client: TestClient, ampicillin: str) -> None:
    """250 mg/kg/d is above the usual range (WARN), below the block limit: numbers and a finding."""
    out = client.post(
        "/api/single-dose-calculations",
        json={
            "version_id": ampicillin,
            "weight": qty("2.0", "kg"),
            "daily_dose": qty("250", "mg/kg/d"),
        },
    ).json()
    assert out["status"] == "ok"
    assert out["rounded"] is not None
    assert out["preparation"] is not None
    assert out["findings"]
    assert {f["severity"] for f in out["findings"]} == {"warn"}


def test_infusion_version_is_unavailable_here(client: TestClient) -> None:
    out = client.post(
        "/api/single-dose-calculations",
        json={
            "version_id": calc_body(client)["version_id"],
            "weight": qty("2.4", "kg"),
            "daily_dose": qty("100", "mg/kg/d"),
        },
    ).json()
    assert out["status"] == "unavailable"
    assert out["reason"] == "wrong_workflow"


def test_single_dose_needs_the_ward_code(locked_client: TestClient) -> None:
    assert locked_client.post("/api/single-dose-calculations", json={}).status_code == 401


def test_matches_list_the_single_dose_protocol(client: TestClient, ampicillin: str) -> None:  # P-06
    medication = medication_of_version(client, ampicillin)
    match = client.post(
        "/api/protocol-matches", json={"medication_id": medication, "weight": qty("3.2", "kg")}
    ).json()["matches"][0]
    assert match["workflow"] == "single_dose"
    assert match["concentration"] is None


def test_seeded_choice_keeps_both_options_without_choosing(client: TestClient) -> None:
    out = client.post(
        "/api/single-dose-calculations",
        json={
            "version_id": version_for(client, "Ampicillin", "3.2"),
            "weight": qty("3.2", "kg"),
            "daily_dose": qty("100", "mg/kg/d"),
        },
    ).json()
    assert out["status"] == "ok"
    assert out["offers_choice"] is True
    assert out["rounded"] is None
    assert [option["amount"] for option in out["options"]] == [qty("100", "mg"), qty("110", "mg")]
