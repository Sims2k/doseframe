"""Helpers shared by the tests. Fictitious data only: these numbers check formulas."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from typing import Any

from doseframe.findings import Severity
from doseframe.protocols import (
    Actor,
    CaseDirection,
    Limit,
    LimitTarget,
    ReferenceCase,
    StandardConcentrationScheme,
    StockSolution,
    UserRole,
    VersionContent,
    WeightScope,
)
from doseframe.units import Quantity, unit


def q(value: str, symbol: str) -> Quantity:
    return Quantity.of(value, symbol)


ADRENALINE_1MG = StockSolution("Adrenalin 1 mg/ml (fictitious)", q("1", "mg/ml"))
INSULIN_U100 = StockSolution("Insulin U100 (fictitious)", q("100", "IU/ml"))

TODAY = date(2026, 10, 6)
NOW = datetime(2026, 10, 6, 9, 0, tzinfo=UTC)
EDITOR = Actor("eve", frozenset({UserRole.EDITOR}))
EDITOR_2 = Actor("ed", frozenset({UserRole.EDITOR}))
APPROVER = Actor("anna", frozenset({UserRole.APPROVER}))
APPROVING_EDITOR = Actor("eve", frozenset({UserRole.EDITOR, UserRole.APPROVER}))
ADMIN = Actor("adam", frozenset({UserRole.ADMIN}))
ROUNDING_KEYS = frozenset({"none", "nearest_pump_step", "nearest_step"})

CASE_A = ReferenceCase(
    CaseDirection.DOSE_TO_RATE, q("2.4", "kg"), q("0.02", "µg/kg/min"), q("0.096", "ml/h")
)
CASE_A_REVERSE = ReferenceCase(
    CaseDirection.RATE_TO_DOSE, q("2.4", "kg"), q("0.10", "ml/h"), q("0.020833", "µg/kg/min")
)


def adrenaline_content(**changes: Any) -> VersionContent:
    """Fictitious adrenaline below 10 kg: 1.5 mg ad 50 ml = 30 µg/ml, reference cases A."""
    content = VersionContent(
        weight_scope=WeightScope(q("0.3", "kg"), q("10", "kg")),
        dose_unit=unit("µg/kg/min"),
        usual_dose_units=(unit("µg/kg/h"),),
        scheme=StandardConcentrationScheme(
            drug_amount=q("1.5", "mg"),
            final_volume=q("50", "ml"),
            diluent="G 5 %",
            stock_solutions=(ADRENALINE_1MG,),
            concentration_unit=unit("µg/ml"),
        ),
        reference_cases=(CASE_A, CASE_A_REVERSE),
        review_due=date(2027, 10, 1),
        limits=(
            Limit(
                LimitTarget.DOSE,
                Severity.WARN,
                "fictitious",
                lower=q("0.01", "µg/kg/min"),
                upper=q("1", "µg/kg/min"),
            ),
            Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("2", "µg/kg/min")),
        ),
        device_profile_id="demo-pump",
        notes=("Carrier solution runs in parallel (fictitious note)",),
        source="Fictitious example for development - not a clinical protocol",
        fictitious=True,
    )
    return replace(content, **changes)
