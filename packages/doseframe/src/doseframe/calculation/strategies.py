"""The default calculation strategies shipped with the framework.

They share the dose-rate relation and differ in where the final concentration comes from: fixed
for a standard concentration, scaled with the patient's weight for an individual preparation.
"""

from __future__ import annotations

from dataclasses import dataclass

from doseframe.calculation import relation
from doseframe.calculation.derivation import CalculationStep, Derivation
from doseframe.units import Quantity, Role, Unit


class _RelationStrategy:
    """Shared dose-rate conversion; subclasses supply `concentration_for`."""

    def concentration_for(self, weight: Quantity) -> Derivation:
        raise NotImplementedError

    def dose_to_rate(
        self, dose: Quantity, weight: Quantity, concentration: Quantity | None = None
    ) -> Derivation:
        used = concentration if concentration is not None else self.concentration_for(weight).value
        return relation.dose_to_rate(dose, weight, used)

    def rate_to_dose(
        self,
        rate: Quantity,
        weight: Quantity,
        dose_unit: Unit,
        concentration: Quantity | None = None,
    ) -> Derivation:
        used = concentration if concentration is not None else self.concentration_for(weight).value
        return relation.rate_to_dose(rate, weight, used, dose_unit)


@dataclass(frozen=True, slots=True)
class StandardConcentrationStrategy(_RelationStrategy):
    """The syringe is always the same; the rate follows weight and dose."""

    final_concentration: Quantity

    def concentration_for(self, weight: Quantity) -> Derivation:
        relation.require_positive(weight, Role.WEIGHT, "weight")
        return Derivation(self.final_concentration)


@dataclass(frozen=True, slots=True)
class IndividualPreparationStrategy(_RelationStrategy):
    """The drug amount in the syringe is scaled with the weight: factor × weight / final volume."""

    preparation_factor: Quantity
    final_volume: Quantity

    def concentration_for(self, weight: Quantity) -> Derivation:
        relation.require_positive(weight, Role.WEIGHT, "weight")
        amount = self.preparation_factor * weight
        concentration = amount / self.final_volume
        return (
            Derivation(self.preparation_factor)
            .then(CalculationStep("drug_amount", "×", (self.preparation_factor, weight), amount))
            .then(
                CalculationStep(
                    "final_concentration", "÷", (amount, self.final_volume), concentration
                )
            )
        )


@dataclass(frozen=True, slots=True)
class TwoStepPreparationStrategy(_RelationStrategy):
    """Like the individual preparation, with the drug drawn from an intermediate stock solution.

    The intermediate concentration is part of the calculation path, so a second person can see
    which stock the per-kg amount comes from.
    """

    preparation_factor: Quantity
    final_volume: Quantity
    intermediate_concentration: Quantity

    def concentration_for(self, weight: Quantity) -> Derivation:
        relation.require_positive(weight, Role.WEIGHT, "weight")
        amount = self.preparation_factor * weight
        stock_volume = amount / self.intermediate_concentration
        concentration = amount / self.final_volume
        return (
            Derivation(self.preparation_factor)
            .then(CalculationStep("drug_amount", "×", (self.preparation_factor, weight), amount))
            .then(
                CalculationStep(
                    "stock_volume",
                    "÷",
                    (amount, self.intermediate_concentration),
                    stock_volume,
                )
            )
            .then(
                CalculationStep(
                    "final_concentration", "÷", (amount, self.final_volume), concentration
                )
            )
        )
