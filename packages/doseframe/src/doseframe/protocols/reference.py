"""Reference cases: worked examples with known results that a version must reproduce."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from enum import StrEnum
from typing import cast

from doseframe.findings import Severity, blocking
from doseframe.protocols.limits import Limit, LimitTarget
from doseframe.protocols.schemes import (
    InfusionScheme,
    PreparationScheme,
    SingleDoseScheme,
    Workflow,
)
from doseframe.protocols.single_dose import (
    SingleDoseSetup,
    evaluate_single_dose,
)
from doseframe.units import DoseframeError, Quantity, Role, Unit, is_allowed, unit


class CaseDirection(StrEnum):
    DOSE_TO_RATE = "dose_to_rate"
    RATE_TO_DOSE = "rate_to_dose"
    DAILY_DOSE_TO_ADMINISTRATION = "daily_dose_to_administration"

    @property
    def workflow(self) -> Workflow:
        return (
            Workflow.SINGLE_DOSE
            if self is CaseDirection.DAILY_DOSE_TO_ADMINISTRATION
            else Workflow.INFUSION
        )


@dataclass(frozen=True, slots=True)
class ReferenceCase:
    """A worked example: for this weight and input, the protocol must give `expected`.

    `expected` is written with the precision the clinician checked, and a computed value passes
    when it equals `expected` rounded to that many decimal places (0.020833 matches 0.0208333…).
    A single-dose case also names its `stock_label` and the `expected_volume` to draw.
    """

    direction: CaseDirection
    weight: Quantity
    input: Quantity
    expected: Quantity
    stock_label: str | None = None
    expected_volume: Quantity | None = None

    def evaluate(
        self,
        scheme: PreparationScheme,
        dose_unit: Unit,
        setup: SingleDoseSetup | None = None,
        limits: tuple[Limit, ...] = (),
        max_deviation: Decimal | None = None,
    ) -> CaseResult:
        if scheme.workflow is not self.direction.workflow:
            return CaseResult(self, None, passed=False, error="case does not fit the workflow")
        if self.direction is CaseDirection.DAILY_DOSE_TO_ADMINISTRATION:
            return self._evaluate_single_dose(
                cast(SingleDoseScheme, scheme), dose_unit, setup, limits, max_deviation
            )
        strategy = cast(InfusionScheme, scheme).create_calculation()  # only infusion has rates
        try:
            if self.direction is CaseDirection.DOSE_TO_RATE:
                computed = strategy.dose_to_rate(self.input, self.weight).value
            else:
                computed = strategy.rate_to_dose(self.input, self.weight, dose_unit).value
            computed = computed.to(self.expected.unit)
        except DoseframeError as exc:
            return CaseResult(self, None, passed=False, error=str(exc))
        return CaseResult(self, computed, passed=_matches(computed, self.expected))

    def _evaluate_single_dose(  # noqa: PLR0911
        self,
        scheme: SingleDoseScheme,
        dose_unit: Unit,
        setup: SingleDoseSetup | None,
        limits: tuple[Limit, ...],
        max_deviation: Decimal | None,
    ) -> CaseResult:
        if self.expected_volume is None:
            return CaseResult(self, None, passed=False, error="expected_volume is required")
        if not scheme.stock_solutions:
            return CaseResult(self, None, passed=False, error="no stock solution")
        try:
            stock = scheme.stock(self.stock_label or scheme.stock_solutions[0].label)
            outcome = evaluate_single_dose(
                scheme, stock, self.input, self.weight, setup, max_deviation
            )
            if blocking(outcome.findings):
                codes = "; ".join(f.code for f in outcome.findings)
                return CaseResult(self, outcome.rounded, passed=False, error=codes)
            for option in outcome.options:
                if option.amount is None or not option.is_usable():
                    continue
                amount = option.amount.to(self.expected.unit)
                if outcome.offers_choice:
                    matches = amount == self.expected and option.volume == self.expected_volume
                else:
                    matches = _matches(amount, self.expected) and _matches(
                        option.volume, self.expected_volume
                    )
                if not matches:
                    continue
                assert option.delivered_daily_dose is not None
                values = {
                    LimitTarget.DOSE: (self.input, option.delivered_daily_dose),
                    LimitTarget.WITHDRAWAL_VOLUME: (option.volume,),
                }
                outside = any(
                    limit.violated_by(value)
                    for limit in limits
                    if limit.severity is Severity.BLOCK
                    for value in values.get(limit.target, ())
                )
                if not outside:
                    return CaseResult(self, option.amount, passed=True)
                return CaseResult(
                    self, option.amount, passed=False, error="outside a hard protocol limit"
                )
        except DoseframeError as exc:
            return CaseResult(self, None, passed=False, error=str(exc))
        if outcome.offers_choice:
            return CaseResult(
                self, None, passed=False, error="expected drawable option unavailable"
            )
        return CaseResult(self, outcome.rounded, passed=False)

    def units_fit(self, dose_unit: Unit) -> bool:
        if not is_allowed(self.weight.unit, Role.WEIGHT):
            return False
        if self.direction is CaseDirection.DAILY_DOSE_TO_ADMINISTRATION:
            return (
                self.input.unit == dose_unit
                and is_allowed(self.expected.unit, Role.DRUG_AMOUNT)
                and (self.expected_volume is None or self.expected_volume.unit == unit("ml"))
            )
        if self.direction is CaseDirection.DOSE_TO_RATE:
            return self.input.unit == dose_unit and is_allowed(self.expected.unit, Role.RATE)
        return is_allowed(self.input.unit, Role.RATE) and self.expected.unit == dose_unit


@dataclass(frozen=True, slots=True)
class CaseResult:
    case: ReferenceCase
    computed: Quantity | None
    passed: bool
    error: str | None = None


def _matches(computed: Quantity, expected: Quantity) -> bool:
    """A computed value matches when it equals `expected` rounded to its decimal places."""
    exponent = expected.value.as_tuple().exponent
    if not isinstance(exponent, int):
        return False
    return computed.value.quantize(expected.value) == expected.value
