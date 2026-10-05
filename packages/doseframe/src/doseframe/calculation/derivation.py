"""A value together with the steps that produced it, for the visible calculation path."""

from __future__ import annotations

from dataclasses import dataclass

from doseframe.units import Quantity


@dataclass(frozen=True, slots=True)
class CalculationStep:
    """One step of a calculation: ``operands[0] <operation> operands[1] = result``.

    `key` names the step for the interface ("dose_for_weight", "per_hour", "to_volume", ...).
    For a unit conversion, `operation` is ``"convert"`` and there is a single operand.
    """

    key: str
    operation: str
    operands: tuple[Quantity, ...]
    result: Quantity


@dataclass(frozen=True, slots=True)
class Derivation:
    value: Quantity
    steps: tuple[CalculationStep, ...] = ()

    def then(self, step: CalculationStep) -> Derivation:
        return Derivation(step.result, (*self.steps, step))
