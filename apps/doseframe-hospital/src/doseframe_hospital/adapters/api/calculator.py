"""The bedside endpoints: CalculationRouter, the controller of ring 3 (Adapter).

Case data arrives only in POST bodies, is passed to the use case, and is never stored, logged
or cached. Responses carry ``Cache-Control: no-store``.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response

from doseframe import CalculationRequest, ReverseCheckRequest, Role
from doseframe_hospital.adapters.api import presenters
from doseframe_hospital.adapters.api.deps import Container, require_ward_access
from doseframe_hospital.adapters.api.schemas import CalculationIn, MatchIn, ReverseCheckIn

router = APIRouter(prefix="/api", tags=["calculator"], dependencies=[Depends(require_ward_access)])


def _no_store(response: Response) -> None:
    response.headers["Cache-Control"] = "no-store"


@router.get("/medications")
def medications(container: Container) -> list[dict[str, Any]]:
    return [
        {"id": m.id, "name": m.name, "active_ingredient": m.active_ingredient}
        for m in container.match.medications_in_use()
    ]


@router.post("/protocol-matches")
def protocol_matches(body: MatchIn, container: Container, response: Response) -> dict[str, Any]:
    _no_store(response)
    weight = body.weight.to_quantity("weight")
    matches = container.match.execute(body.medication_id, weight)
    return {"matches": [presenters.match(m) for m in matches]}


@router.post("/calculations")
def calculations(body: CalculationIn, container: Container, response: Response) -> dict[str, Any]:
    _no_store(response)
    request = CalculationRequest(
        version_id=body.version_id,
        weight=body.weight.to_quantity("weight"),
        dose=body.dose.to_quantity("dose", Role.DOSE),
        stock_label=body.stock_label,
        setting=body.setting.to_quantity("setting") if body.setting else None,
    )
    return presenters.calculation(container.calculate.execute(request))


@router.post("/reverse-checks")
def reverse_checks(
    body: ReverseCheckIn, container: Container, response: Response
) -> dict[str, Any]:
    _no_store(response)
    request = ReverseCheckRequest(
        version_id=body.version_id,
        weight=body.weight.to_quantity("weight"),
        rate=body.rate.to_quantity("rate"),
        label_drug_amount=_opt(body.label_drug_amount, "label_drug_amount"),
        label_final_volume=_opt(body.label_final_volume, "label_final_volume"),
        prescribed_dose=_opt(body.prescribed_dose, "prescribed_dose", Role.DOSE),
    )
    return presenters.reverse_check(container.check.execute(request))


def _opt(value: Any, name: str, role: Role | None = None) -> Any:
    return value.to_quantity(name, role) if value is not None else None
