"""Helpers shared by the tests. Fictitious data only: these numbers check formulas."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Any

from doseframe.findings import Severity
from doseframe.protocols import (
    Actor,
    CaseDirection,
    DeviceProfile,
    Limit,
    LimitTarget,
    Range,
    ReferenceCase,
    SingleDoseScheme,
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
AMPICILLIN_100 = StockSolution("Ampicillin 100 mg/ml (fictitious)", q("100", "mg/ml"))
CAFFEINE_20 = StockSolution("Coffeincitrat 20 mg/ml (fictitious)", q("20", "mg/ml"))
SYRINGE_2ML = DeviceProfile(
    "syringe-2", "Spritze 2 ml", step_size=q("0.1", "ml"), settable_range=Range(None, q("2", "ml"))
)
SYRINGE_1ML = DeviceProfile(
    "syringe-1", "Spritze 1 ml", step_size=q("0.1", "ml"), settable_range=Range(None, q("1", "ml"))
)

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


AMPICILLIN_CASE = ReferenceCase(
    CaseDirection.DAILY_DOSE_TO_ADMINISTRATION,
    q("3.2", "kg"),
    q("100", "mg/kg/d"),
    q("110", "mg"),
    stock_label=AMPICILLIN_100.label,
    expected_volume=q("1.1", "ml"),
)
CAFFEINE_CASE = ReferenceCase(
    CaseDirection.DAILY_DOSE_TO_ADMINISTRATION,
    q("0.76", "kg"),
    q("10", "mg/kg/d"),
    q("4", "mg"),
    stock_label=CAFFEINE_20.label,
    expected_volume=q("0.2", "ml"),
)


def _single_dose(  # noqa: PLR0917
    stock: StockSolution,
    doses: int,
    case: ReferenceCase,
    warn: tuple[str, str],
    block: str,
    device: str,
) -> VersionContent:
    return VersionContent(
        weight_scope=WeightScope(q("0.3", "kg"), q("10", "kg")),
        dose_unit=unit("mg/kg/d"),
        scheme=SingleDoseScheme(
            diluent="Aqua ad inj.", stock_solutions=(stock,), doses_per_day=doses
        ),
        reference_cases=(case,),
        review_due=date(2027, 10, 1),
        limits=(
            Limit(
                LimitTarget.DOSE,
                Severity.WARN,
                "fictitious",
                lower=q(warn[0], "mg/kg/d"),
                upper=q(warn[1], "mg/kg/d"),
            ),
            Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q(block, "mg/kg/d")),
        ),
        rounding_policy_key="nearest_step",
        device_profile_id=device,
        max_rounding_deviation_pct=Decimal("15"),
        fictitious=True,
    )


def ampicillin_content(**changes: Any) -> VersionContent:
    """Fictitious ampicillin: 100 mg/kg/d in 3 doses from 100 mg/ml, 0.1 ml steps, 2 ml syringe."""
    return replace(
        _single_dose(AMPICILLIN_100, 3, AMPICILLIN_CASE, ("50", "200"), "400", "syringe-2"),
        **changes,
    )


def caffeine_content(**changes: Any) -> VersionContent:
    """Fictitious caffeine citrate: 10 mg/kg/d in 2 doses of 20 mg/ml, 0.1 ml steps, 1 ml."""
    return replace(
        _single_dose(CAFFEINE_20, 2, CAFFEINE_CASE, ("5", "20"), "40", "syringe-1"),
        **changes,
    )
