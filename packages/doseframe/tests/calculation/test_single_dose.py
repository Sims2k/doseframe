from __future__ import annotations

from decimal import Decimal

import pytest
from support import q

from doseframe import DividedDailyDoseStrategy, Quantity, Role, SingleDoseStrategy
from doseframe.calculation import StructuralError
from doseframe.units import UnitRoleError


def test_is_a_single_dose_strategy() -> None:
    assert isinstance(DividedDailyDoseStrategy(3), SingleDoseStrategy)


def test_ampicillin_per_administration() -> None:  # AT-20, exact part
    d = DividedDailyDoseStrategy(3).amount_per_administration(q("100", "mg/kg/d"), q("3.2", "kg"))
    assert d.value.unit.symbol == "mg"
    assert d.value.value.quantize(Decimal("0.01")) == Decimal("106.67")
    assert [s.key for s in d.steps] == ["dose_for_weight", "daily_amount", "per_administration"]
    assert all(len(s.operands) == 2 for s in d.steps)


def test_caffeine_per_administration() -> None:  # AT-21, exact part
    assert DividedDailyDoseStrategy(2).amount_per_administration(
        q("10", "mg/kg/d"), q("0.76", "kg")
    ).value == q("3.8", "mg")


def test_grams_of_body_weight_work() -> None:
    d = DividedDailyDoseStrategy(2).amount_per_administration(
        q("10", "mg/kg/d"), Quantity.of("760", "g", Role.WEIGHT)
    )
    assert d.value == q("3.8", "mg")


def test_absolute_daily_dose_skips_the_weight() -> None:
    d = DividedDailyDoseStrategy(4).amount_per_administration(q("2000", "mg/d"), q("20", "kg"))
    assert d.value == q("500", "mg")
    assert [s.key for s in d.steps] == ["daily_amount", "per_administration"]


@pytest.mark.parametrize(
    ("daily", "weight", "error"),
    [
        (q("0.02", "µg/kg/min"), q("3", "kg"), StructuralError),
        (q("0", "mg/kg/d"), q("3", "kg"), StructuralError),
        (q("-1", "mg/kg/d"), q("3", "kg"), StructuralError),
        (q("100", "mg/kg/d"), q("0", "kg"), StructuralError),
        (q("100", "mg/kg/d"), q("3", "ml"), UnitRoleError),
    ],
)
def test_inputs_are_checked_before_arithmetic(
    daily: Quantity, weight: Quantity, error: type[Exception]
) -> None:
    with pytest.raises(error):
        DividedDailyDoseStrategy(3).amount_per_administration(daily, weight)
