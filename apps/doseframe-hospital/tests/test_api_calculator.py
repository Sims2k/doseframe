"""The bedside API: contract, blocked and unavailable answers (spec Section 9.3, AT-01, AT-08)."""

from __future__ import annotations

from typing import Any

from app_support import login, medication, qty, version_for
from fastapi.testclient import TestClient

from doseframe_hospital.infrastructure.container import DoseframeContainer


def calculate(client: TestClient, **body: object) -> dict[str, Any]:
    response = client.post("/api/calculations", json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_medications_list_only_what_is_in_use(client: TestClient) -> None:
    names = [m["name"] for m in client.get("/api/medications").json()]
    assert names == [
        "Adrenalin (fictitious)",
        "Example drug B (fictitious)",
        "Insulin (fictitious)",
    ]


def test_example_a_over_http(client: TestClient) -> None:
    """AT-01 through the API: 0.096 ml/h, +4.17 % at 0.10 ml/h."""
    vid = version_for(client, "Adrenalin", "2.4")
    result = calculate(
        client,
        version_id=vid,
        weight=qty("2.4", "kg"),
        dose=qty("0.02", "µg/kg/min"),
        setting=qty("0.10", "ml/h"),
    )
    assert result["status"] == "ok"
    assert result["exact_rate"]["value"] == {"value": "0.096", "unit": "ml/h"}
    assert result["deviation_pct"] == "4.16666666667"
    assert result["dose_at_setting"]["value"] == {"value": "0.0208333333333", "unit": "µg/kg/min"}
    steps = result["exact_rate"]["steps"]
    assert [s["result"]["value"] for s in steps] == ["0.048", "2.88", "0.096"]
    assert result["preparation"]["final_concentration"] == {"value": "30", "unit": "µg/ml"}
    assert result["version"]["fictitious"] is True
    assert [f["code"] for f in result["findings"]] == ["rate_below_low_rate_threshold"]


def test_ten_kg_matches_the_upper_protocol(client: TestClient) -> None:
    body = {"medication_id": medication(client, "Adrenalin"), "weight": qty("10.0", "kg")}
    matches = client.post("/api/protocol-matches", json=body).json()["matches"]
    assert [m["version"]["protocol_name"] for m in matches] == ["Adrenalin ≥ 10 kg"]
    assert matches[0]["concentration"] == {"value": "300", "unit": "µg/ml"}


def test_blocked_answers_carry_no_numbers(client: TestClient) -> None:
    vid = version_for(client, "Adrenalin", "2.4")
    result = calculate(client, version_id=vid, weight=qty("2.4", "kg"), dose=qty("20", "µg/kg/min"))
    assert result["status"] == "blocked"
    assert set(result) == {"status", "version", "findings"}
    blocking = [f for f in result["findings"] if f["severity"] == "block"]
    assert blocking[0]["code"] == "dose_above_limit"
    assert blocking[0]["params"]["justification"] == "fictitious"


def test_wrong_role_for_the_dose_is_a_422_without_the_value(client: TestClient) -> None:
    vid = version_for(client, "Adrenalin", "2.4")
    response = client.post(
        "/api/calculations",
        json={"version_id": vid, "weight": qty("2.4", "kg"), "dose": qty("0.3", "mg/kg")},
    )
    assert response.status_code == 422
    assert response.json()["error"]["code"] == "invalid_quantity"
    assert "0.3" not in response.text


def test_json_numbers_are_refused(client: TestClient) -> None:
    vid = version_for(client, "Adrenalin", "2.4")
    response = client.post(
        "/api/calculations",
        json={
            "version_id": vid,
            "weight": {"value": 2.4, "unit": "kg"},
            "dose": qty("1", "µg/kg/min"),
        },
    )
    assert response.status_code == 422
    assert response.json()["error"]["fields"] == ["body.weight.value"]
    assert "2.4" not in response.text


def test_withdrawn_version_answers_with_the_fallback(
    client: TestClient, container: DoseframeContainer
) -> None:
    """AT-08: a screen that confirmed the version before the withdrawal gets no numbers."""
    vid = version_for(client, "Adrenalin", "2.4")
    login(client, "approver")
    response = client.post(
        f"/api/versions/{vid}/withdraw",
        json={"reason": "error found", "fallback_note": "Paper table, page 3"},
    )
    assert response.status_code == 200
    result = calculate(
        client, version_id=vid, weight=qty("2.4", "kg"), dose=qty("0.02", "µg/kg/min")
    )
    assert result == {
        "status": "unavailable",
        "reason": "withdrawn",
        "fallback_note": "Paper table, page 3",
        "since": "2026-10-06T09:00:00+00:00",
    }


def test_reverse_check_over_http(client: TestClient) -> None:
    vid = version_for(client, "Example drug B", "3.4")
    response = client.post(
        "/api/reverse-checks",
        json={
            "version_id": vid,
            "weight": qty("3.4", "kg"),
            "rate": qty("1", "ml/h"),
            "label_drug_amount": qty("0.9", "mg"),
            "label_final_volume": qty("50", "ml"),
            "prescribed_dose": qty("0.1", "µg/kg/min"),
        },
    )
    result = response.json()
    assert response.headers["cache-control"] == "no-store"
    assert result["status"] == "ok"
    assert result["implied_preparation_weight"] == {"value": "3", "unit": "kg"}
    assert result["concentration_source"] == "label"
    assert result["delivered_dose"]["value"]["unit"] == "µg/kg/min"
    assert "prepared_for_other_weight" in [f["code"] for f in result["findings"]]


def test_reverse_check_unavailable(client: TestClient, container: DoseframeContainer) -> None:
    response = client.post(
        "/api/reverse-checks",
        json={"version_id": "nope", "weight": qty("3", "kg"), "rate": qty("1", "ml/h")},
    )
    assert response.json()["status"] == "unavailable"
    assert response.json()["reason"] == "not_found"


def test_reverse_check_blocked(client: TestClient) -> None:
    vid = version_for(client, "Adrenalin", "2.4")
    response = client.post(
        "/api/reverse-checks",
        json={
            "version_id": vid,
            "weight": qty("2.4", "kg"),
            "rate": qty("1", "ml/h"),
            "label_drug_amount": qty("1.5", "mg"),
        },
    )
    assert response.json()["status"] == "blocked"


def test_health(client: TestClient) -> None:
    assert client.get("/api/health").json() == {"status": "ok", "storage": "ok"}
