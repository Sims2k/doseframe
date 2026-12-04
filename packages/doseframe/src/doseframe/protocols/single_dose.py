"""One evaluation of a divided daily dose, shared by approval and the bedside (P-03)."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol

from doseframe.calculation import Derivation, deviation_pct
from doseframe.findings import Finding, Severity, blocking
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
class DoseOption:
    amount: Quantity | None
    volume: Quantity
    deviation_pct: Decimal | None
    delivered_daily_dose: Quantity | None
    preparation: DosePreparation | None
    findings: tuple[Finding, ...]

    def is_usable(self) -> bool:
        return self.preparation is not None and not blocking(self.findings)


@dataclass(frozen=True, slots=True)
class SingleDoseOutcome:
    exact: Derivation | None
    exact_volume: Quantity | None
    options: tuple[DoseOption, ...]
    offers_choice: bool
    findings: tuple[Finding, ...]

    # Keep the single-result accessors for existing nearest-step clients.
    @property
    def legacy_option(self) -> DoseOption | None:
        return self.options[0] if self.options and not self.offers_choice else None

    @property
    def rounded(self) -> Quantity | None:
        return self.legacy_option.amount if self.legacy_option else None

    @property
    def rounded_volume(self) -> Quantity | None:
        return self.legacy_option.volume if self.legacy_option else None

    @property
    def deviation_pct(self) -> Decimal | None:
        return self.legacy_option.deviation_pct if self.legacy_option else None

    @property
    def preparation(self) -> DosePreparation | None:
        return self.legacy_option.preparation if self.legacy_option else None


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


def evaluate_single_dose(  # noqa: PLR0917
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
    offers_choice = bool(getattr(setup.rounding, "offers_choice", False))
    try:
        exact = scheme.create_calculation().amount_per_administration(daily_dose, weight)
        exact_volume = scheme.prepare_dose(exact.value, stock).volume
        if offers_choice:
            candidates = getattr(setup.rounding, "candidates", None)
            volumes = candidates(exact_volume, setup.device) if candidates is not None else ()
        else:
            rounded = setup.rounding.round(exact_volume, setup.device)
            volumes = () if rounded is None else (rounded,)
        options = tuple(
            _evaluate_option(
                scheme,
                stock,
                exact.value,
                volume,
                weight,
                daily_dose.unit,
                setup.device,
                max_deviation,
            )
            for volume in volumes
        )
    except DoseframeError as exc:
        return _stop(Finding(getattr(exc, "code", "invalid_input"), Severity.BLOCK, str(exc)))
    if not options:
        finding = Finding("rounding_unavailable", Severity.BLOCK, "the rounding rule gave no value")
        return SingleDoseOutcome(exact, exact_volume, (), offers_choice, (finding,))
    return SingleDoseOutcome(
        exact, exact_volume, options, offers_choice, () if offers_choice else options[0].findings
    )


def _evaluate_option(  # noqa: PLR0917
    scheme: SingleDoseScheme,
    stock: StockSolution,
    exact: Quantity,
    volume: Quantity,
    weight: Quantity,
    dose_unit: Unit,
    device: DeviceProfile,
    max_deviation: Decimal | None,
) -> DoseOption:
    findings = _drawable_findings(volume, device)
    if findings:
        return DoseOption(None, volume, None, None, None, findings)
    amount = (volume * stock.strength).to(exact.unit)
    deviation = deviation_pct(amount, exact)
    findings = tuple(rounding_deviation_findings(deviation, max_deviation))
    delivered = delivered_daily_dose(amount, scheme.doses_per_day, weight, dose_unit)
    preparation = scheme.prepare_dose(amount, stock)
    return DoseOption(amount, volume, deviation, delivered, preparation, findings)


def _drawable_findings(volume: Quantity, device: DeviceProfile) -> tuple[Finding, ...]:
    assert device.settable_range is not None
    minimum, capacity = device.settable_range.lower, device.settable_range.upper
    if not volume.is_positive():
        return (
            Finding("not_drawable", Severity.BLOCK, "the dose is too small to draw accurately"),
        )
    if minimum is not None and volume < minimum:
        return (
            Finding(
                "below_syringe_minimum",
                Severity.BLOCK,
                f"{volume} is less than the syringe can set ({minimum})",
                {"value": str(volume), "minimum": str(minimum)},
            ),
        )
    if capacity is not None and volume > capacity:
        return (
            Finding(
                "above_syringe_capacity",
                Severity.BLOCK,
                f"{volume} is more than the syringe holds ({capacity})",
                {"value": str(volume), "capacity": str(capacity)},
            ),
        )
    return ()


def delivered_daily_dose(
    amount: Quantity, doses_per_day: int, weight: Quantity, dose_unit: Unit
) -> Quantity:
    """The daily dose that the rounded amount delivers, in the protocol's unit."""
    per_day = amount * doses_per_day / Quantity.of("1", "d")
    if is_weight_based_dose(dose_unit):
        per_day = per_day / weight
    return per_day.to(dose_unit)


def _stop(*findings: Finding) -> SingleDoseOutcome:
    return SingleDoseOutcome(None, None, (), False, tuple(findings))
