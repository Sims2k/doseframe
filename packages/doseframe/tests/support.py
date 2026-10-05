"""Helpers shared by the tests. Fictitious data only."""

from __future__ import annotations

from doseframe.protocols import StockSolution
from doseframe.units import Quantity


def q(value: str, symbol: str) -> Quantity:
    return Quantity.of(value, symbol)


ADRENALINE_1MG = StockSolution("Adrenalin 1 mg/ml (fictitious)", q("1", "mg/ml"))
INSULIN_U100 = StockSolution("Insulin U100 (fictitious)", q("100", "IU/ml"))
