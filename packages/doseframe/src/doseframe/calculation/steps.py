"""Device increments shared by dose and pump calculations."""

from __future__ import annotations

from doseframe.calculation.errors import StructuralError
from doseframe.units import CONTEXT, Quantity


def neighbouring_steps(value: Quantity, step: Quantity) -> tuple[Quantity, ...]:
    """Return adjacent multiples in the value's unit, retaining zero below the first step."""
    if not step.is_positive() or value.value < 0:
        raise StructuralError(
            "not_positive", "a device step must be positive and its value non-negative"
        )
    count, remainder = CONTEXT.divmod(value.to(step.unit).value, step.value)
    if remainder == 0:
        return (value,)
    lower = CONTEXT.multiply(count, step.value)
    upper = CONTEXT.add(lower, step.value)
    return (Quantity(lower, step.unit).to(value.unit), Quantity(upper, step.unit).to(value.unit))
