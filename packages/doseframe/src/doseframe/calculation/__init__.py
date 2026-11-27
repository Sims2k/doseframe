"""Calculation: the strategy interface (hot-spot 1), the default strategies, and their results."""

from __future__ import annotations

from doseframe.calculation.derivation import CalculationStep, Derivation
from doseframe.calculation.errors import StructuralError
from doseframe.calculation.infusion import InfusedEstimate, estimate_infused
from doseframe.calculation.relation import deviation_pct, dose_to_rate, rate_to_dose
from doseframe.calculation.single_dose import DividedDailyDoseStrategy, SingleDoseStrategy
from doseframe.calculation.steps import neighbouring_steps
from doseframe.calculation.strategies import (
    IndividualPreparationStrategy,
    StandardConcentrationStrategy,
    TwoStepPreparationStrategy,
)
from doseframe.calculation.strategy import CalculationStrategy

__all__ = [
    "CalculationStep",
    "CalculationStrategy",
    "Derivation",
    "DividedDailyDoseStrategy",
    "IndividualPreparationStrategy",
    "InfusedEstimate",
    "SingleDoseStrategy",
    "StandardConcentrationStrategy",
    "StructuralError",
    "TwoStepPreparationStrategy",
    "deviation_pct",
    "dose_to_rate",
    "estimate_infused",
    "neighbouring_steps",
    "rate_to_dose",
]
