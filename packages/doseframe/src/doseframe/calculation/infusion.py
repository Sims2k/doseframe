"""How much a running perfusor has delivered: an estimate at a constant rate (V2-05)."""

from __future__ import annotations

from dataclasses import dataclass

from doseframe.calculation.relation import require_positive
from doseframe.units import Quantity, Role


@dataclass(frozen=True, slots=True)
class InfusedEstimate:
    """Assumes the pump ran at this rate the whole time; it is not measured delivery."""

    volume: Quantity
    drug_amount: Quantity


def estimate_infused(
    rate: Quantity, running_for: Quantity, concentration: Quantity
) -> InfusedEstimate:
    require_positive(rate, Role.RATE, "rate")
    require_positive(running_for, Role.DURATION, "running_for")
    require_positive(concentration, Role.CONCENTRATION, "concentration")
    volume = (rate * running_for).to("ml")
    amount = (volume * concentration).to(concentration.unit.terms[0][0].symbol)
    return InfusedEstimate(volume, amount)
