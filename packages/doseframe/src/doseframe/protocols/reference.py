"""Reference cases: worked examples with known results that a version must reproduce."""

from __future__ import annotations

from dataclasses import dataclass
from enum import StrEnum
from typing import cast

from doseframe.protocols.schemes import InfusionScheme, PreparationScheme
from doseframe.units import DoseframeError, Quantity, Role, Unit, is_allowed


class CaseDirection(StrEnum):
    DOSE_TO_RATE = "dose_to_rate"
    RATE_TO_DOSE = "rate_to_dose"


@dataclass(frozen=True, slots=True)
class ReferenceCase:
    """A worked example: for this weight and input, the protocol must give `expected`.

    `expected` is written with the precision the clinician checked, and a computed value passes
    when it equals `expected` rounded to that many decimal places (0.020833 matches 0.0208333…).
    """

    direction: CaseDirection
    weight: Quantity
    input: Quantity
    expected: Quantity

    def evaluate(self, scheme: PreparationScheme, dose_unit: Unit) -> CaseResult:
        strategy = cast(InfusionScheme, scheme).create_strategy()  # only infusion has rates
        try:
            if self.direction is CaseDirection.DOSE_TO_RATE:
                computed = strategy.dose_to_rate(self.input, self.weight).value
            else:
                computed = strategy.rate_to_dose(self.input, self.weight, dose_unit).value
            computed = computed.to(self.expected.unit)
        except DoseframeError as exc:
            return CaseResult(self, None, passed=False, error=str(exc))
        exponent = self.expected.value.as_tuple().exponent
        rounded = (
            computed.value.quantize(self.expected.value) if isinstance(exponent, int) else None
        )
        return CaseResult(self, computed, passed=rounded == self.expected.value)

    def units_fit(self, dose_unit: Unit) -> bool:
        if not is_allowed(self.weight.unit, Role.WEIGHT):
            return False
        if self.direction is CaseDirection.DOSE_TO_RATE:
            return self.input.unit == dose_unit and is_allowed(self.expected.unit, Role.RATE)
        return is_allowed(self.input.unit, Role.RATE) and self.expected.unit == dose_unit


@dataclass(frozen=True, slots=True)
class CaseResult:
    case: ReferenceCase
    computed: Quantity | None
    passed: bool
    error: str | None = None
