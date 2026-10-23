"""The divided daily dose (V2-09): one interface, one default implementation."""

from __future__ import annotations

from dataclasses import dataclass
from decimal import Decimal
from typing import Protocol, runtime_checkable

from doseframe.calculation.derivation import CalculationStep, Derivation
from doseframe.calculation.errors import StructuralError
from doseframe.calculation.relation import require_positive
from doseframe.units import DIMENSIONLESS, Quantity, Role, is_weight_based_dose, unit
from doseframe.units.catalog import D

ONE_DAY = Quantity.of("1", "d")


@runtime_checkable
class SingleDoseStrategy(Protocol):
    """Turns a daily dose into the amount of one administration."""

    def amount_per_administration(self, daily_dose: Quantity, weight: Quantity) -> Derivation: ...


@dataclass(frozen=True, slots=True)
class DividedDailyDoseStrategy:
    """Daily dose (per kg or absolute) × weight × 1 d ÷ administrations per day."""

    doses_per_day: int

    def amount_per_administration(self, daily_dose: Quantity, weight: Quantity) -> Derivation:
        require_positive(daily_dose, Role.DOSE, "daily_dose")
        require_positive(weight, Role.WEIGHT, "weight")
        if daily_dose.unit.terms[-1] != (D, -1):
            raise StructuralError("not_a_daily_dose", f"{daily_dose.unit.symbol} is not per day")
        if type(self.doses_per_day) is not int or self.doses_per_day < 1:
            raise StructuralError("not_positive", "at least one administration per day")
        derivation = Derivation(daily_dose)
        per_day = daily_dose
        if is_weight_based_dose(daily_dose.unit):
            per_day = daily_dose * weight
            derivation = derivation.then(
                CalculationStep("dose_for_weight", "×", (daily_dose, weight), per_day)
            )
        amount_unit = unit(per_day.unit.terms[0][0].symbol)
        daily_amount = (per_day * ONE_DAY).to(amount_unit)
        derivation = derivation.then(
            CalculationStep("daily_amount", "×", (per_day, ONE_DAY), daily_amount)
        )
        count = Quantity(Decimal(self.doses_per_day), DIMENSIONLESS)
        amount = daily_amount / count
        return derivation.then(
            CalculationStep("per_administration", "÷", (daily_amount, count), amount)
        )
