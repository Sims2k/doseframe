"""The bedside endpoints: CalculationRouter, the controller of ring 3 (Adapter).

Case data arrives only in POST bodies, is passed to the use case, and is never stored, logged
or cached. Responses carry ``Cache-Control: no-store``.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Response

from doseframe import (
    CalculationRequest,
    DoseframeError,
    Quantity,
    ReverseCheckRequest,
    Role,
    SingleDoseRequest,
)
from doseframe_hospital.adapters.api import presenters
from doseframe_hospital.adapters.api.deps import Container, require_ward_access
from doseframe_hospital.adapters.api.errors import ApiError
from doseframe_hospital.adapters.api.schemas import (
    CalculationIn,
    LabelAmountConversionIn,
    MatchIn,
    ReverseCheckIn,
    SingleDoseIn,
)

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
    weight = body.weight.to_quantity("weight", Role.WEIGHT)
    matches = container.match.execute(body.medication_id, weight)
    requires_label = container.match.label_required(body.medication_id, weight)
    return {
        "matches": [
            {**presenters.match(m), "requires_label_concentration": requires_label} for m in matches
        ],
        "request_id": body.request_id,
    }


@router.post("/calculations")
def calculations(body: CalculationIn, container: Container, response: Response) -> dict[str, Any]:
    _no_store(response)
    request = CalculationRequest(
        version_id=body.version_id,
        weight=body.weight.to_quantity("weight", Role.WEIGHT),
        dose=body.dose.to_quantity("dose", Role.DOSE),
        stock_label=body.stock_label,
        setting=body.setting.to_quantity("setting") if body.setting else None,
    )
    out = presenters.calculation(container.calculate.execute(request))
    out["request_id"] = body.request_id
    return out


@router.post("/label-amount-conversions")
def label_amount_conversion(body: LabelAmountConversionIn, response: Response) -> dict[str, Any]:
    _no_store(response)
    amount = body.amount.to_quantity("amount", Role.DRUG_AMOUNT)
    try:
        target = Quantity.of("1", body.target_unit, Role.DRUG_AMOUNT).unit
        converted = amount.to(target)
    except DoseframeError:
        raise ApiError(422, "invalid_quantity", "incompatible label amount units") from None
    return {"amount": presenters.quantity(converted), "request_id": body.request_id}


@router.post("/reverse-checks")
def reverse_checks(
    body: ReverseCheckIn, container: Container, response: Response
) -> dict[str, Any]:
    return _reverse_check(body, container, response, require_label_if_ambiguous=True)


@router.post("/counterchecks")
def counterchecks(body: ReverseCheckIn, container: Container, response: Response) -> dict[str, Any]:
    return _reverse_check(body, container, response, require_label_if_ambiguous=False)


def _reverse_check(
    body: ReverseCheckIn,
    container: Container,
    response: Response,
    *,
    require_label_if_ambiguous: bool,
) -> dict[str, Any]:
    _no_store(response)
    request = ReverseCheckRequest(
        version_id=body.version_id,
        weight=body.weight.to_quantity("weight", Role.WEIGHT),
        rate=body.rate.to_quantity("rate"),
        label_drug_amount=_opt(body.label_drug_amount, "label_drug_amount"),
        label_final_volume=_opt(body.label_final_volume, "label_final_volume"),
        prescribed_dose=_opt(body.prescribed_dose, "prescribed_dose", Role.DOSE),
        running_for=_opt(body.running_for, "running_for", Role.DURATION),
        comparison_rate=_opt(body.comparison_rate, "comparison_rate", Role.RATE),
        require_label_if_ambiguous=require_label_if_ambiguous,
    )
    out = presenters.reverse_check(container.check.execute(request))
    out["request_id"] = body.request_id
    return out


@router.post("/single-dose-calculations")
def single_dose_calculations(
    body: SingleDoseIn, container: Container, response: Response
) -> dict[str, Any]:
    _no_store(response)
    request = SingleDoseRequest(
        version_id=body.version_id,
        weight=body.weight.to_quantity("weight", Role.WEIGHT),
        daily_dose=body.daily_dose.to_quantity("daily_dose", Role.DOSE),
        stock_label=body.stock_label,
    )
    out = presenters.single_dose(container.single_dose.execute(request))
    out["request_id"] = body.request_id
    return out


def _opt(value: Any, name: str, role: Role | None = None) -> Any:
    return value.to_quantity(name, role) if value is not None else None
