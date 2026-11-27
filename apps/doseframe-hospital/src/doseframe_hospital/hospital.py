"""Hospital-wide facts that are not part of any one protocol."""

from __future__ import annotations

from decimal import Decimal

from doseframe import Quantity, WeightScope, unit

PLAUSIBLE_WEIGHT = WeightScope(
    Quantity(Decimal("0.3"), unit("kg")), Quantity(Decimal("150"), unit("kg"))
)
"""The weights a protocol may cover at all (V3-12). Protocols keep these bounds, so a weight
outside them finds no protocol; the standard name shows a bound equal to them as open
("< 10 kg" instead of "0,3 bis < 10 kg")."""
