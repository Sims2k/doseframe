"""Fictitious schemes from the worked examples of the clinical specification (Section 15).

These numbers check formulas. They are not dosing recommendations.
"""

from __future__ import annotations

import pytest
from support import ADRENALINE_1MG, INSULIN_U100, q

from doseframe.protocols import (
    IndividualPreparationScheme,
    StandardConcentrationScheme,
    StockSolution,
    TwoStepPreparationScheme,
)
from doseframe.units import unit


@pytest.fixture
def example_a_scheme() -> StandardConcentrationScheme:
    """Example A: 1.5 mg ad 50 ml = 30 µg/ml."""
    return StandardConcentrationScheme(
        drug_amount=q("1.5", "mg"),
        final_volume=q("50", "ml"),
        diluent="G 5 %",
        stock_solutions=(ADRENALINE_1MG, StockSolution("Adrenalin 0.1 mg/ml", q("0.1", "mg/ml"))),
        concentration_unit=unit("µg/ml"),
    )


@pytest.fixture
def example_b_scheme() -> IndividualPreparationScheme:
    """Example B: 0.3 mg/kg ad 50 ml, reference rate 1 ml/h."""
    return IndividualPreparationScheme(
        preparation_factor=q("0.3", "mg/kg"),
        final_volume=q("50", "ml"),
        diluent="NaCl 0.9 %",
        stock_solutions=(StockSolution("Example drug 1 mg/ml (fictitious)", q("1", "mg/ml")),),
        reference_rate=q("1", "ml/h"),
    )


@pytest.fixture
def example_e_scheme() -> TwoStepPreparationScheme:
    """Example E: U100 insulin, 1 ml + 9 ml = 10 IU/ml, then 5 IU/kg ad 50 ml."""
    return TwoStepPreparationScheme(
        stock_solutions=(INSULIN_U100,),
        dilution_product_volume=q("1", "ml"),
        dilution_diluent_volume=q("9", "ml"),
        intermediate_diluent="Aqua",
        preparation_factor=q("5", "IU/kg"),
        final_volume=q("50", "ml"),
        diluent="NaCl 0.9 %",
        shelf_life_note="Stock solution: 24 h in the fridge (fictitious)",
        reference_rate=q("1", "ml/h"),
    )
