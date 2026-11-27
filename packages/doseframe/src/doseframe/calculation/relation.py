"""The relation between dose and pump rate, shared by every preparation scheme.

    weight-based dose:  rate = dose × weight / concentration
    absolute dose:      rate = dose / concentration

Whether the weight enters follows from the dose unit (it has a "per kg"), never from a flag or a
medication name. Every step keeps its unit and is recorded for the calculation path.
"""

from __future__ import annotations

from decimal import Decimal

from doseframe.calculation.derivation import CalculationStep, Derivation
from doseframe.calculation.errors import StructuralError
from doseframe.units import (
    CONTEXT,
    Dimension,
    IncompatibleUnitError,
    Quantity,
    Role,
    Unit,
    is_weight_based_dose,
    require_role,
    unit,
)
from doseframe.units.catalog import H

ML_PER_H = unit("ml/h")


def dose_to_rate(dose: Quantity, weight: Quantity, concentration: Quantity) -> Derivation:
    require_positive(dose, Role.DOSE, "dose")
    require_positive(weight, Role.WEIGHT, "weight")
    require_positive(concentration, Role.CONCENTRATION, "concentration")

    derivation = Derivation(dose)
    amount_per_time = dose
    if is_weight_based_dose(dose.unit):
        amount_per_time = dose * weight
        derivation = derivation.then(
            CalculationStep("dose_for_weight", "×", (dose, weight), amount_per_time)
        )
    per_hour_unit = Unit(((amount_per_time.unit.terms[0][0], 1), (H, -1)))
    if amount_per_time.unit != per_hour_unit:
        per_hour = amount_per_time.to(per_hour_unit)
        derivation = derivation.then(
            CalculationStep("per_hour", "convert", (amount_per_time,), per_hour)
        )
        amount_per_time = per_hour
    rate = amount_per_time / concentration
    if not rate.unit.is_compatible(ML_PER_H):
        raise IncompatibleUnitError(
            f"{dose.unit.symbol} and {concentration.unit.symbol} do not give a rate"
        )
    rate = rate.to(ML_PER_H)
    return derivation.then(
        CalculationStep("to_volume", "÷", (amount_per_time, concentration), rate)
    )


def rate_to_dose(
    rate: Quantity, weight: Quantity, concentration: Quantity, dose_unit: Unit
) -> Derivation:
    require_positive(rate, Role.RATE, "rate")
    require_positive(weight, Role.WEIGHT, "weight")
    require_positive(concentration, Role.CONCENTRATION, "concentration")
    require_role(dose_unit, Role.DOSE)

    amount_per_hour = rate * concentration
    if not amount_per_hour.unit.is_compatible(Unit(((dose_unit.terms[0][0], 1), (H, -1)))):
        raise IncompatibleUnitError(
            f"{concentration.unit.symbol} does not give a dose in {dose_unit.symbol}"
        )
    derivation = Derivation(rate).then(
        CalculationStep("to_amount", "×", (rate, concentration), amount_per_hour)
    )
    value = amount_per_hour
    if is_weight_based_dose(dose_unit):
        value = amount_per_hour / weight
        derivation = derivation.then(
            CalculationStep("per_weight", "÷", (amount_per_hour, weight), value)
        )
    dose = value.to(dose_unit)
    if dose.unit == value.unit:
        return derivation
    # One unit per step (V3-02): time first, then body weight, then the drug amount. A single
    # change keeps its one step, named for the prescribed unit as before.
    target = {atom.dimension: (atom, exp) for atom, exp in dose_unit.terms}
    terms = list(value.unit.terms)
    changes = [
        i
        for i in reversed(range(len(terms)))
        if target.get(terms[i][0].dimension, terms[i]) != terms[i]
    ]
    if len(changes) <= 1:
        return derivation.then(CalculationStep("to_dose_unit", "convert", (value,), dose))
    current = value
    for i in changes:
        terms[i] = target[terms[i][0].dimension]
        following = current.to(Unit(tuple(terms)))
        key = _CONVERSION_KEYS[terms[i][0].dimension]
        derivation = derivation.then(CalculationStep(key, "convert", (current,), following))
        current = following
    return derivation


_CONVERSION_KEYS = {
    Dimension.TIME: "to_time_unit",
    Dimension.BODY_MASS: "to_weight_unit",
    Dimension.DRUG_MASS: "to_amount_unit",
    Dimension.DRUG_ACTIVITY: "to_amount_unit",
    Dimension.VOLUME: "to_volume_unit",
}


def require_positive(q: Quantity, role: Role, name: str) -> None:
    """The unit must fit the role, and the value must be greater than zero."""
    require_role(q.unit, role)
    if not q.is_positive():
        raise StructuralError("not_positive", f"{name} must be greater than zero, got {q}")


def deviation_pct(actual: Quantity, target: Quantity) -> Decimal:
    """(actual − target) / target × 100. Undefined for a target of zero, which is refused."""
    if not target.is_positive():
        raise StructuralError("not_positive", f"deviation needs a positive target, got {target}")
    difference = (actual - target).value
    return CONTEXT.multiply(CONTEXT.divide(difference, target.value), Decimal(100))
