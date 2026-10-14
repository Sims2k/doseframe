"""Hot-spot 1: the calculation strategy (Strategy pattern)."""

from __future__ import annotations

from typing import Protocol, runtime_checkable

from doseframe.calculation.derivation import Derivation
from doseframe.units import Quantity, Unit


@runtime_checkable
class CalculationStrategy(Protocol):
    """Converts between dose and pump rate for one preparation scheme.

    Every implementation either returns a `Derivation` with a valid unit or raises a
    `DoseframeError`. It never returns a bare number, None, or a value that is not positive.
    """

    def concentration_for(self, weight: Quantity) -> Derivation:
        """The final concentration the protocol prescribes for this weight."""
        ...

    def dose_to_rate(
        self, dose: Quantity, weight: Quantity, concentration: Quantity | None = None
    ) -> Derivation:
        """The pump rate in ml/h. `concentration` overrides the protocol's, for label checks."""
        ...

    def rate_to_dose(
        self,
        rate: Quantity,
        weight: Quantity,
        dose_unit: Unit,
        concentration: Quantity | None = None,
    ) -> Derivation:
        """The dose a rate delivers, in `dose_unit`."""
        ...
