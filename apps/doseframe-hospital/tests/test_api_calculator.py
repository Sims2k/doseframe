"""The bedside API: contract, blocked and unavailable answers (spec Section 9.3, AT-01, AT-08)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from app_support import (
    FakeClock,
    adrenaline_id,
    calc_body,
    login,
    medication,
    qty,
    version_for,
)
from fastapi.testclient import TestClient

from doseframe_hospital.infrastructure.app import create_app
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.settings import Settings


def calculate(client: TestClient, **body: object) -> dict[str, Any]:
    response = client.post("/api/calculations", json=body)
    assert response.status_code == 200, response.text
    assert response.headers["cache-control"] == "no-store"
    return response.json()


def test_medications_list_only_what_is_in_use(client: TestClient) -> None:
    names = [m["name"] for m in client.get("/api/medications").json()]
    assert names == [
        "Adrenalin",
        "Ampicillin",
        "Clonidin",
        "Coffeincitrat",
        "Dobutamin",
        "Dopamin",
        "Esketamin",
        "Example drug B",
        "Furosemid",
        "Insulin",
        "Midazolam",
        "Morphin",
        "Noradrenalin",
        "Prostaglandin E1",
        "Sufentanil",
        "Theophyllin",
        "Vecuronium",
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
    # the Perfusor Space profile warns only below 0.01 ml/h, so 0.096 ml/h draws no finding
    assert result["findings"] == []


def test_ten_kg_matches_the_upper_protocol(client: TestClient) -> None:
    body = {"medication_id": medication(client, "Adrenalin"), "weight": qty("10.0", "kg")}
    matches = client.post("/api/protocol-matches", json=body).json()["matches"]
    names = [m["version"]["protocol_name"] for m in matches]
    assert names == ["Adrenalin 300 µg/ml · G 5 % · ≥ 10 kg"]
    assert matches[0]["concentration"] == {"value": "300", "unit": "µg/ml"}


def test_blocked_answers_carry_no_numbers(client: TestClient) -> None:
    vid = version_for(client, "Adrenalin", "2.4")
    result = calculate(client, version_id=vid, weight=qty("2.4", "kg"), dose=qty("20", "µg/kg/min"))
    assert result["status"] == "blocked"
    assert set(result) == {"status", "version", "trace", "findings", "request_id"}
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
        "request_id": None,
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
    assert client.get("/api/health").json() == {
        "status": "ok",
        "storage": "ok",
        "disposable": False,
    }


def test_health_reports_disposable(settings: Settings, clock: FakeClock) -> None:
    disposable = replace(settings, disposable_database=True)
    with TestClient(create_app(disposable, clock)) as client:
        assert client.get("/api/health").json()["disposable"] is True


def test_grams_are_accepted_for_weight(client: TestClient) -> None:  # AT-15
    out = client.post("/api/calculations", json=calc_body(client, weight=qty("760", "g"))).json()
    assert out["status"] == "ok"
    assert out["weight_kg"] == {"value": "0.76", "unit": "kg"}


def test_conversion_and_usual_range(client: TestClient) -> None:  # AT-13
    out = client.post(
        "/api/calculations", json=calc_body(client, dose=qty("1.2", "µg/kg/h"))
    ).json()
    assert out["dose_entered"] == {"value": "1.2", "unit": "µg/kg/h"}
    assert out["dose"] == {"value": "0.02", "unit": "µg/kg/min"}
    assert out["usual_range"]["upper"] == {"value": "1", "unit": "µg/kg/min"}


def test_version_number_for_the_badge(client: TestClient) -> None:  # V3-12, replaces V2-08
    out = client.post("/api/calculations", json=calc_body(client)).json()
    assert out["version"]["number"] == 1
    assert out["trace"]["version_number"] == 1
    assert out["version"]["device_name"].endswith("Warnschwelle unbestätigt)")


def test_trace_and_request_id(client: TestClient) -> None:
    out = client.post("/api/calculations", json={**calc_body(client), "request_id": "r-7"}).json()
    assert out["request_id"] == "r-7"
    assert out["trace"]["version_number"] == 1


def test_blocked_answers_carry_the_request_id_and_no_numbers(client: TestClient) -> None:
    body = {**calc_body(client, dose=qty("1", "IU/kg/h")), "request_id": "r-8"}
    out = client.post("/api/calculations", json=body).json()
    assert out["status"] == "blocked"
    assert out["request_id"] == "r-8"
    assert "exact_rate" not in out
    assert out["trace"]["version_number"] == 1
    for key in ("dose_entered", "dose_views", "weight_kg", "usual_range", "dose", "weight"):
        assert key not in out


def test_a_too_high_dose_is_blocked_without_case_numbers(client: TestClient) -> None:
    out = client.post(
        "/api/calculations", json=calc_body(client, dose=qty("20", "µg/kg/min"))
    ).json()
    assert out["status"] == "blocked"
    for key in ("dose_entered", "dose_views", "weight_kg", "usual_range", "dose", "weight"):
        assert key not in out


def test_a_blocked_reverse_check_carries_no_numbers(client: TestClient) -> None:
    version_id = calc_body(client)["version_id"]
    body = {
        "version_id": version_id,
        "weight": qty("12", "kg"),
        "rate": qty("0.10", "ml/h"),
        "running_for": qty("2", "h"),
        "request_id": "r-9",
    }
    out = client.post("/api/reverse-checks", json=body).json()
    assert out["status"] == "blocked"
    assert out["request_id"] == "r-9"
    assert "trace" in out
    for key in ("infused", "dose_views", "weight_kg", "usual_range", "delivered_dose", "weight"):
        assert key not in out


def test_750_kg_matches_no_protocol(client: TestClient) -> None:  # AT-16
    body = {"medication_id": adrenaline_id(client), "weight": qty("750", "kg")}
    out = client.post("/api/protocol-matches", json=body).json()
    assert out["matches"] == []


def test_below_the_usual_range_warns_and_keeps_the_number(client: TestClient) -> None:  # AT-17
    out = client.post(
        "/api/calculations", json=calc_body(client, dose=qty("0.005", "µg/kg/min"))
    ).json()
    assert out["status"] == "ok"
    assert ("dose_below_limit", "warn") in {(f["code"], f["severity"]) for f in out["findings"]}


def test_switching_stock_changes_only_the_draw_volume(client: TestClient) -> None:  # AT-24
    body = calc_body(client)
    one = client.post(
        "/api/calculations", json={**body, "stock_label": "Adrenalin 1 mg/ml (fictitious)"}
    ).json()
    tenth = client.post(
        "/api/calculations", json={**body, "stock_label": "Adrenalin 0,1 mg/ml (fictitious)"}
    ).json()

    def draw(r: dict[str, Any]) -> dict[str, str]:
        return next(s["volume"] for s in r["preparation"]["steps"] if s["kind"] == "draw")

    assert draw(one) == {"value": "1.5", "unit": "ml"}
    assert draw(tenth) == {"value": "15", "unit": "ml"}
    for key in ("drug_amount", "final_volume", "final_concentration"):
        assert one["preparation"][key] == tenth["preparation"][key]


def test_matches_carry_workflow_and_units(client: TestClient) -> None:
    body = {"medication_id": adrenaline_id(client), "weight": qty("2.4", "kg")}
    match = client.post("/api/protocol-matches", json=body).json()["matches"][0]
    assert match["workflow"] == "infusion"
    assert match["units"]["dose"]["default"] == "µg/kg/min"
    assert match["units"]["dose"]["usual"] == ["µg/kg/h"]
    assert match["units"]["weight"] == ["kg", "g"]


def test_reverse_check_estimate_over_http(client: TestClient) -> None:  # AT-19
    body = {
        "version_id": calc_body(client)["version_id"],
        "weight": qty("2.4", "kg"),
        "rate": qty("0.10", "ml/h"),
        "running_for": qty("2", "h"),
        "label_drug_amount": qty("1.5", "mg"),
        "label_final_volume": qty("50", "ml"),
    }
    out = client.post("/api/reverse-checks", json=body).json()
    assert out["infused"] == {
        "volume": {"value": "0.2", "unit": "ml"},
        "drug_amount": {"value": "0.006", "unit": "mg"},  # in the label's unit: 6 µg
        "estimate": True,
    }
    assert out["weight_kg"] == {"value": "2.4", "unit": "kg"}


def test_label_amount_units_and_conversion(client: TestClient) -> None:
    body = {
        "version_id": version_for(client, "Adrenalin", "2.4"),
        "weight": qty("2.4", "kg"),
        "rate": qty("0.01", "ml/h"),
        "label_final_volume": qty("50", "ml"),
    }
    doses = []
    for amount in (qty("30", "mg"), qty("30000", "µg")):
        out = client.post("/api/reverse-checks", json={**body, "label_drug_amount": amount}).json()
        assert out["status"] == "ok", out
        doses.append(out["delivered_dose"]["value"])
    assert doses[0] == doses[1]
    out = client.post(
        "/api/reverse-checks",
        json={
            **body,
            "version_id": version_for(client, "Insulin", "2.4"),
            "label_drug_amount": qty("30000", "µg"),
        },
    ).json()
    assert out["status"] == "blocked"
    out = client.post(
        "/api/label-amount-conversions",
        json={"amount": qty("30000", "µg"), "target_unit": "mg", "request_id": "label-1"},
    )
    assert out.status_code == 200
    assert out.headers["cache-control"] == "no-store"
    assert out.json() == {"amount": qty("30", "mg"), "request_id": "label-1"}


def test_calculation_offers_checked_neighbours_without_setting_the_pump(client: TestClient) -> None:
    out = client.post("/api/calculations", json=calc_body(client)).json()
    assert out["status"] == "ok"
    assert out["setting"] is None
    assert [step["setting"] for step in out["setting_steps"]] == [
        qty("0.09", "ml/h"),
        qty("0.1", "ml/h"),
    ]
    assert out["setting_steps"][0]["deviation_pct"] == "-6.25"
    assert out["setting_steps"][1]["delivered_dose"] == qty("0.0208333333333", "µg/kg/min")

    out = client.post(
        "/api/calculations", json=calc_body(client, dose=qty("0.001", "µg/kg/min"))
    ).json()
    assert [step["setting"] for step in out["setting_steps"]] == [qty("0.01", "ml/h")]


def test_unknown_syringe_cannot_default_when_approved_strengths_differ(client: TestClient) -> None:
    body = {
        "version_id": version_for(client, "Midazolam", "2"),
        "weight": qty("2", "kg"),
        "rate": qty("0.1", "ml/h"),
    }
    response = client.post("/api/reverse-checks", json=body).json()
    assert response["status"] == "blocked"
    assert "label_concentration_required" in [f["code"] for f in response["findings"]]
    assert "delivered_dose" not in response

    same_amount_and_volume = {
        **body,
        "label_drug_amount": qty("50", "mg"),
        "label_final_volume": qty("50", "ml"),
    }
    labelled = client.post("/api/reverse-checks", json=same_amount_and_volume).json()
    known_recipe = client.post("/api/counterchecks", json=body).json()
    assert labelled["status"] == known_recipe["status"] == "ok"
    assert labelled["delivered_dose"]["value"] == known_recipe["delivered_dose"]["value"]


@pytest.mark.parametrize("weight", ["9.9", "10"])
def test_label_is_required_across_weight_bands(client: TestClient, weight: str) -> None:
    # Adrenalin < 10 kg is 30 µg/ml, ≥ 10 kg is 300 µg/ml: a running syringe from the band the
    # patient has just left must not be read with today's protocol (review P1-1).
    version = version_for(client, "Adrenalin", weight)
    body = {"version_id": version, "weight": qty(weight, "kg"), "rate": qty("1", "ml/h")}
    out = client.post("/api/reverse-checks", json=body).json()
    assert out["status"] == "blocked"
    assert "label_concentration_required" in [f["code"] for f in out["findings"]]
    medication_id = medication(client, "Adrenalin")
    matches = client.post(
        "/api/protocol-matches", json={"medication_id": medication_id, "weight": qty(weight, "kg")}
    ).json()["matches"]
    assert all(m["requires_label_concentration"] for m in matches)


def test_single_strength_drug_keeps_the_blank_label(client: TestClient) -> None:
    body = {
        "version_id": version_for(client, "Insulin", "2.4"),
        "weight": qty("2.4", "kg"),
        "rate": qty("1", "ml/h"),
    }
    assert client.post("/api/reverse-checks", json=body).json()["status"] == "ok"


def test_label_amount_in_grams_gives_the_same_dose(client: TestClient) -> None:
    body = {
        "version_id": version_for(client, "Adrenalin", "2.4"),
        "weight": qty("2.4", "kg"),
        "rate": qty("0.1", "ml/h"),
        "label_final_volume": qty("50", "ml"),
    }
    doses = []
    for amount in (qty("1.5", "mg"), qty("1500", "µg"), qty("0.0015", "g")):
        out = client.post("/api/reverse-checks", json={**body, "label_drug_amount": amount}).json()
        assert out["status"] == "ok", out
        doses.append(out["delivered_dose"]["value"])
    assert doses[0] == doses[1] == doses[2]
