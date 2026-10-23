"""One evaluation of a divided daily dose, shared by approval and the bedside (P-03)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from doseframe.calculation import Derivation, deviation_pct
from doseframe.findings import Finding, Severity
from doseframe.protocols.device import DeviceProfile
from doseframe.protocols.schemes import DosePreparation, SingleDoseScheme, StockSolution
from doseframe.units import DoseframeError, Quantity, Unit, is_weight_based_dose, unit

ML = unit("ml")


class Rounds(Protocol):
    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None: ...


@dataclass(frozen=True, slots=True)
class SingleDoseSetup:
    """The protocol's rounding rule with its syringe profile."""

    rounding: Rounds
    device: DeviceProfile | None


@dataclass(frozen=True, slots=True)
class SingleDoseOutcome:
    exact: Derivation | None
    exact_volume: Quantity | None
    rounded_volume: Quantity | None
    rounded: Quantity | None
    deviation_pct: Decimal | None
    preparation: DosePreparation | None
    findings: tuple[Finding, ...]


def syringe_findings(device: DeviceProfile | None) -> list[Finding]:
    """A drawable dose needs a positive step in ml and a capacity in ml (P-04)."""
    if device is None:
        return [Finding("syringe_profile_missing", Severity.BLOCK, "no syringe profile on file")]
    step = device.step_size
    capacity = device.settable_range.upper if device.settable_range else None
    minimum = device.settable_range.lower if device.settable_range else None
    ok = (
        step is not None
        and step.unit.is_compatible(ML)
        and step.is_positive()
        and capacity is not None
        and capacity.unit.is_compatible(ML)
        and capacity >= step
        and (minimum is None or (minimum.unit.is_compatible(ML) and minimum <= capacity))
    )
    if ok:
        return []
    return [
        Finding(
            "syringe_profile_incomplete",
            Severity.BLOCK,
            f"{device.name}: step and capacity in ml are required",
            {"device": device.name},
        )
    ]


def deviation_limit_findings(maximum: Decimal | None) -> list[Finding]:
    """The maximum rounding deviation must be present and above 0 up to 100 %."""
    if maximum is None:
        return [
            Finding(
                "rounding_deviation_missing",
                Severity.BLOCK,
                "a maximum rounding deviation is required",
            )
        ]
    if not (maximum.is_finite() and Decimal(0) < maximum <= Decimal(100)):
        return [
            Finding(
                "rounding_deviation_invalid",
                Severity.BLOCK,
                "the maximum rounding deviation is above 0 and at most 100 %",
                {"maximum": str(maximum)},
            )
        ]
    return []


def rounding_deviation_findings(deviation: Decimal, maximum: Decimal | None) -> list[Finding]:
    """Up to the maximum nothing, above it WARN, above twice it BLOCK (V2-18)."""
    if (
        maximum is None or not maximum.is_finite() or abs(deviation) <= maximum
    ):  # invalid: validate()
        return []
    severity = Severity.BLOCK if abs(deviation) > 2 * maximum else Severity.WARN
    return [
        Finding(
            "rounding_deviation_high",
            severity,
            f"rounding changes the dose by {deviation:.1f} %",
            {"deviation_pct": f"{deviation:.1f}", "maximum": str(maximum)},
        )
    ]


def evaluate_single_dose(  # noqa: PLR0911, PLR0917
    scheme: SingleDoseScheme,
    stock: StockSolution,
    daily_dose: Quantity,
    weight: Quantity,
    setup: SingleDoseSetup | None,
    max_deviation: Decimal | None,
) -> SingleDoseOutcome:
    invalid = deviation_limit_findings(max_deviation)
    if invalid:
        return _stop(*invalid)
    if setup is None:
        return _stop(
            Finding(
                "rounding_unavailable", Severity.BLOCK, "no rounding rule with a syringe profile"
            )
        )
    config = syringe_findings(setup.device)
    if config or setup.device is None or setup.device.settable_range is None:
        return _stop(*config)
    capacity = setup.device.settable_range.upper
    try:
        exact = scheme.create_strategy().amount_per_administration(daily_dose, weight)
        exact_volume = scheme.prepare_dose(exact.value, stock).volume
        rounded_volume = setup.rounding.round(exact_volume, setup.device)
    except DoseframeError as exc:
        return _stop(Finding(getattr(exc, "code", "invalid_input"), Severity.BLOCK, str(exc)))
    if rounded_volume is None:
        return _partial(
            exact,
            exact_volume,
            None,
            Finding("rounding_unavailable", Severity.BLOCK, "the rounding rule gave no value"),
        )
    if not rounded_volume.is_positive():
        return _partial(
            exact,
            exact_volume,
            rounded_volume,
            Finding("not_drawable", Severity.BLOCK, "the dose is too small to draw accurately"),
        )
    minimum = setup.device.settable_range.lower
    if minimum is not None and rounded_volume < minimum:
        return _partial(
            exact,
            exact_volume,
            rounded_volume,
            Finding(
                "below_syringe_minimum",
                Severity.BLOCK,
                f"{rounded_volume} is less than the syringe can set ({minimum})",
                {"value": str(rounded_volume), "minimum": str(minimum)},
            ),
        )
    if capacity is not None and rounded_volume > capacity:
        return _partial(
            exact,
            exact_volume,
            rounded_volume,
            Finding(
                "above_syringe_capacity",
                Severity.BLOCK,
                f"{rounded_volume} is more than the syringe holds ({capacity})",
                {"value": str(rounded_volume), "capacity": str(capacity)},
            ),
        )
    rounded = (rounded_volume * stock.strength).to(exact.value.unit)
    deviation = deviation_pct(rounded, exact.value)
    preparation = scheme.prepare_dose(rounded, stock)
    findings = tuple(rounding_deviation_findings(deviation, max_deviation))
    return SingleDoseOutcome(
        exact, exact_volume, rounded_volume, rounded, deviation, preparation, findings
    )


def delivered_daily_dose(
    amount: Quantity, doses_per_day: int, weight: Quantity, dose_unit: Unit
) -> Quantity:
    """The daily dose that the rounded amount delivers, in the protocol's unit."""
    per_day = amount * doses_per_day / Quantity.of("1", "d")
    if is_weight_based_dose(dose_unit):
        per_day = per_day / weight
    return per_day.to(dose_unit)


def _stop(*findings: Finding) -> SingleDoseOutcome:
    return SingleDoseOutcome(None, None, None, None, None, None, tuple(findings))


def _partial(
    exact: Derivation, exact_volume: Quantity, rounded_volume: Quantity | None, finding: Finding
) -> SingleDoseOutcome:
    return SingleDoseOutcome(exact, exact_volume, rounded_volume, None, None, None, (finding,))
