"""Properties every calculation strategy must have (spec Section 4.5)."""

from __future__ import annotations

from decimal import Decimal

from hypothesis import given
from hypothesis import strategies as st
from support import q

from doseframe.calculation import (
    CalculationStrategy,
    IndividualPreparationStrategy,
    StandardConcentrationStrategy,
    TwoStepPreparationStrategy,
)
from doseframe.units import Quantity, unit

positive = st.decimals(min_value=Decimal("0.001"), max_value=Decimal(1000), places=3)
weights = st.decimals(min_value=Decimal("0.4"), max_value=Decimal(150), places=2)
DOSE_UNITS = ["µg/kg/min", "mg/kg/h", "ng/kg/min", "mg/kg/d", "mg/h", "µg/min"]

STRATEGIES: list[CalculationStrategy] = [
    StandardConcentrationStrategy(q("30", "µg/ml")),
    StandardConcentrationStrategy(q("2", "mg/ml")),
    IndividualPreparationStrategy(q("0.3", "mg/kg"), q("50", "ml")),
    TwoStepPreparationStrategy(q("5", "µg/kg"), q("50", "ml"), q("10", "µg/ml")),
]


def close(a: Quantity, b: Quantity) -> bool:
    return abs((a - b).value) <= abs(b.value).scaleb(-25)


@given(
    dose=positive,
    weight=weights,
    dose_unit=st.sampled_from(DOSE_UNITS),
    strategy=st.sampled_from(STRATEGIES),
)
def test_rate_to_dose_inverts_dose_to_rate(
    dose: Decimal, weight: Decimal, dose_unit: str, strategy: CalculationStrategy
) -> None:
    d = Quantity.of(dose, dose_unit)
    w = Quantity.of(weight, "kg")
    rate = strategy.dose_to_rate(d, w).value
    assert rate.symbol == "ml/h"
    assert rate.is_positive()
    back = strategy.rate_to_dose(rate, w, unit(dose_unit)).value
    assert close(back, d)


@given(dose=positive, weight=weights, factor=st.integers(min_value=2, max_value=10))
def test_standard_rate_scales_with_weight(dose: Decimal, weight: Decimal, factor: int) -> None:
    strategy = StandardConcentrationStrategy(q("30", "µg/ml"))
    d = Quantity.of(dose, "µg/kg/min")
    single = strategy.dose_to_rate(d, Quantity.of(weight, "kg")).value
    multiple = strategy.dose_to_rate(d, Quantity.of(weight * factor, "kg")).value
    assert close(multiple, single * factor)


@given(weight=weights)
def test_individual_reference_rate_gives_the_same_dose_for_every_weight(weight: Decimal) -> None:
    strategy = IndividualPreparationStrategy(q("0.3", "mg/kg"), q("50", "ml"))
    dose = strategy.rate_to_dose(q("1", "ml/h"), Quantity.of(weight, "kg"), unit("µg/kg/min"))
    assert close(dose.value, q("0.1", "µg/kg/min"))
