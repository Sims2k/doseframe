"""Helpers for the hospital app tests."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal
from typing import Any

from fastapi.testclient import TestClient

from doseframe import (
    CaseDirection,
    DeviceProfile,
    Limit,
    LimitTarget,
    Quantity,
    Range,
    ReferenceCase,
    Severity,
    SingleDoseScheme,
    StockSolution,
    VersionContent,
    WeightScope,
    unit,
)
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.infrastructure.container import DoseframeContainer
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
    original_names = {
        "Adrenalin": {
            "Adrenalin 30 µg/ml · G 5 % · < 10 kg",
            "Adrenalin 300 µg/ml · G 5 % · ≥ 10 kg",
        },
        "Midazolam": {"Midazolam 1 mg/ml · NaCl 0,9 % · < 10 kg"},
        "Ampicillin": {"Ampicillin 100 mg/ml · 2-ml-Spritze · < 10 kg"},
    }
    if prefix in original_names:
        matches = [
            match
            for match in matches
            if match["version"]["protocol_name"] in original_names[prefix]
        ]
    assert len(matches) == 1, matches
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


def ampicillin_json(container: DoseframeContainer) -> dict[str, Any]:
    """Fictitious ampicillin, 100 mg/kg/d in 3 doses from 100 mg/ml, as the office API takes it.

    The values are those of the framework test fixture; the app does not import framework tests.
    """
    stock = StockSolution("Ampicillin 100 mg/ml (fictitious)", Quantity.of("100", "mg/ml"))
    case = ReferenceCase(
        CaseDirection.DAILY_DOSE_TO_ADMINISTRATION,
        Quantity.of("3.2", "kg"),
        Quantity.of("100", "mg/kg/d"),
        Quantity.of("110", "mg"),
        stock_label=stock.label,
        expected_volume=Quantity.of("1.1", "ml"),
    )
    content = VersionContent(
        weight_scope=WeightScope(Quantity.of("0.3", "kg"), Quantity.of("10", "kg")),
        dose_unit=unit("mg/kg/d"),
        scheme=SingleDoseScheme(diluent="Aqua ad inj.", stock_solutions=(stock,), doses_per_day=3),
        reference_cases=(case,),
        review_due=date(2027, 10, 1),
        limits=(
            Limit(
                LimitTarget.DOSE,
                Severity.WARN,
                "fictitious",
                lower=Quantity.of("50", "mg/kg/d"),
                upper=Quantity.of("200", "mg/kg/d"),
            ),
            Limit(
                LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=Quantity.of("400", "mg/kg/d")
            ),
        ),
        rounding_policy_key="nearest_step",
        device_profile_id="syringe-2",
        max_rounding_deviation_pct=Decimal("15"),
        fictitious=True,
    )
    encoded = container.codec.encode(content)
    assert isinstance(encoded, dict)
    return encoded


def publish_through_office(
    client: TestClient, container: DoseframeContainer, name: str, content: dict[str, Any]
) -> str:
    """Create a medication and a protocol, submit and approve it; return the published version id.

    Uses the development `editor` and `approver` accounts, and saves the syringe profile the
    content names if the database lacks it. The client is signed out again at the end.
    """
    login(client, "editor")
    profile_id = content["device_profile_id"]
    if profile_id not in {p["id"] for p in client.get("/api/device-profiles").json()}:
        syringe = DeviceProfile(
            profile_id,
            "Spritze 2 ml (fictitious)",
            step_size=Quantity.of("0.1", "ml"),
            settable_range=Range(None, Quantity.of("2", "ml")),
        )
        saved = client.put(
            "/api/device-profiles", json={"profile": container.codec.encode(syringe)}
        )
        assert saved.status_code == 200, saved.text
    created = client.post(
        "/api/office/medications", json={"name": f"{name} (fictitious)", "active_ingredient": name}
    )
    assert created.status_code == 200, created.text
    protocol = client.post(
        "/api/protocols",
        json={"medication_id": created.json()["id"], "name": name, "content": content},
    )
    assert protocol.status_code == 200, protocol.text
    version_id: str = protocol.json()["id"]
    submitted = client.post(f"/api/versions/{version_id}/submit")
    assert submitted.status_code == 200, submitted.text
    login(client, "approver")
    approved = client.post(
        f"/api/versions/{version_id}/approve",
        json={"effective_from": container.clock.today().isoformat()},
    )
    assert approved.status_code == 200, approved.text
    client.post("/api/auth/logout")
    return version_id


def medication_of_version(client: TestClient, version_id: str) -> str:
    """The id of the medication a version belongs to (read through the office, as the editor)."""
    login(client, "editor")
    detail = client.get(f"/api/versions/{version_id}")
    client.post("/api/auth/logout")
    assert detail.status_code == 200, detail.text
    medication_id: str = detail.json()["medication"]["id"]
    return medication_id
