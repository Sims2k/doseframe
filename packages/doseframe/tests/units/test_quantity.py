"""Units and quantities (spec Section 3, acceptance tests AT-02 and AT-03)."""

from __future__ import annotations

from decimal import Decimal

import pytest
from hypothesis import given
from hypothesis import strategies as st

from doseframe.units import (
    IncompatibleUnitError,
    Quantity,
    Role,
    UnitError,
    UnitRoleError,
    UnknownUnitError,
    parse_unit,
    unit,
)


class TestConstruction:
    def test_from_decimal_string(self) -> None:
        q = Quantity.of("0.096", "ml/h")
        assert q.value == Decimal("0.096")
        assert q.symbol == "ml/h"

    def test_float_is_refused(self) -> None:
        with pytest.raises(TypeError):
            Quantity.of(0.096, "ml/h")  # ty: ignore[invalid-argument-type]

    def test_float_value_in_constructor_is_refused(self) -> None:
        with pytest.raises(TypeError):
            Quantity(0.096, unit("ml/h"))  # ty: ignore[invalid-argument-type]

    def test_bool_is_refused(self) -> None:
        with pytest.raises(TypeError):
            Quantity.of(True, "ml/h")

    def test_not_a_number(self) -> None:
        with pytest.raises(UnitError):
            Quantity.of("0,096", "ml/h")

    def test_infinity_is_refused(self) -> None:
        with pytest.raises(UnitError):
            Quantity.of("Infinity", "ml/h")

    def test_role_is_enforced(self) -> None:
        with pytest.raises(UnitRoleError):
            Quantity.of("0.3", "mg/kg", Role.DOSE)

    def test_str_is_plain(self) -> None:
        assert str(Quantity.of("0.0960", "ml/h")) == "0.096 ml/h"
        assert str(Quantity.of("1E+2", "ml")) == "100 ml"
        assert repr(Quantity.of("2.4", "kg")) == "Quantity.of('2.4', 'kg')"


class TestParser:
    @pytest.mark.parametrize(
        ("text", "symbol"),
        [
            ("µg/kg/min", "µg/kg/min"),
            ("ug/kg/min", "µg/kg/min"),
            ("mcg/kg/min", "µg/kg/min"),
            ("μg/kg/min", "µg/kg/min"),
            ("IE/kg/h", "IU/kg/h"),
            ("mg/kg/Tag", "mg/kg/d"),
            ("mL/h", "ml/h"),
            (" mg / ml ", "mg/ml"),
        ],
    )
    def test_aliases_give_canonical_symbol(self, text: str, symbol: str) -> None:
        assert parse_unit(text).symbol == symbol

    @pytest.mark.parametrize("text", ["", "/h", "mg//ml", "lbs", "mg/kg/kg", "Mg/ml"])
    def test_unknown_or_malformed(self, text: str) -> None:
        with pytest.raises(UnknownUnitError):
            parse_unit(text)


class TestRoles:
    @pytest.mark.parametrize(
        ("text", "role"),
        [
            ("kg", Role.WEIGHT),
            ("µg/kg/min", Role.DOSE),
            ("mg/kg/d", Role.DOSE),
            ("IU/kg/h", Role.DOSE),
            ("mg/h", Role.DOSE),
            ("ng/kg/min", Role.DOSE),
            ("µg/ml", Role.CONCENTRATION),
            ("IU/ml", Role.CONCENTRATION),
            ("mg/kg", Role.PREPARATION_FACTOR),
            ("IU/kg", Role.PREPARATION_FACTOR),
            ("mg", Role.DRUG_AMOUNT),
            ("IU", Role.DRUG_AMOUNT),
            ("ml", Role.VOLUME),
            ("ml/h", Role.RATE),
        ],
    )
    def test_allowed(self, text: str, role: Role) -> None:
        assert Quantity.of("1", text, role).has_role(role)

    @pytest.mark.parametrize(
        ("text", "role"),
        [
            ("mg/kg", Role.DOSE),  # a preparation factor is not a dose (IN-02)
            ("ml/h", Role.DOSE),
            ("IU/mg", Role.DOSE),
            ("mg/kg/h", Role.PREPARATION_FACTOR),
            ("ml/min", Role.RATE),
            ("kg", Role.DRUG_AMOUNT),
            ("mg/ml", Role.RATE),
        ],
    )
    def test_refused(self, text: str, role: Role) -> None:
        with pytest.raises(UnitRoleError):
            Quantity.of("1", text, role)


class TestConversion:
    def test_ug_to_mg(self) -> None:
        """AT-02: 1000 µg/kg/min is 1 mg/kg/min."""
        assert Quantity.of("1000", "µg/kg/min").to("mg/kg/min") == Quantity.of("1", "mg/kg/min")

    def test_per_hour_to_per_minute(self) -> None:
        """AT-02: 60 µg/kg/h is 1 µg/kg/min, exactly."""
        converted = Quantity.of("60", "µg/kg/h").to("µg/kg/min")
        assert converted.value == Decimal(1)

    def test_per_day(self) -> None:
        assert Quantity.of("2.4", "mg/kg/d").to("mg/kg/h") == Quantity.of("0.1", "mg/kg/h")

    def test_ng_per_min(self) -> None:
        assert Quantity.of("33", "ng/kg/min").to("µg/kg/min").value == Decimal("0.033")

    def test_dose_to_rate_is_impossible(self) -> None:
        with pytest.raises(IncompatibleUnitError):
            Quantity.of("0.02", "µg/kg/min").to("ml/h")

    @pytest.mark.parametrize("mass", ["mg", "µg", "g", "ng"])
    def test_insulin_units_never_become_mass(self, mass: str) -> None:
        """AT-03: there is no conversion between IU and a mass."""
        with pytest.raises(IncompatibleUnitError):
            Quantity.of("1", "IU").to(mass)

    def test_factor_and_dose_never_compare(self) -> None:
        """IN-02: 0.3 mg/kg and 0.3 mg/kg/h are different things."""
        with pytest.raises(IncompatibleUnitError):
            _ = Quantity.of("0.3", "mg/kg") < Quantity.of("0.3", "mg/kg/h")
        assert Quantity.of("0.3", "mg/kg") != Quantity.of("0.3", "mg/kg/h")


class TestArithmetic:
    def test_example_a_chain(self) -> None:
        """The three steps of the clinic document: each keeps its unit."""
        per_minute = Quantity.of("0.02", "µg/kg/min") * Quantity.of("2.4", "kg")
        assert str(per_minute) == "0.048 µg/min"
        per_hour = per_minute.to("µg/h")
        assert str(per_hour) == "2.88 µg/h"
        rate = per_hour / Quantity.of("30", "µg/ml")
        assert str(rate) == "0.096 ml/h"

    def test_mixed_mass_units_cancel(self) -> None:
        rate = Quantity.of("2.88", "µg/h") / Quantity.of("0.03", "mg/ml")
        assert rate.symbol == "ml/h"
        assert rate.value == Decimal("0.096")

    def test_absolute_dose(self) -> None:
        """Example D: 1 mg/h at 2 mg/ml is 0.5 ml/h, no weight."""
        rate = Quantity.of("1", "mg/h") / Quantity.of("2", "mg/ml")
        assert str(rate) == "0.5 ml/h"

    def test_scalar(self) -> None:
        assert Quantity.of("0.048", "µg/min") * 60 == Quantity.of("2.88", "µg/min")
        assert 2 * Quantity.of("1", "ml") == Quantity.of("2", "ml")
        assert Quantity.of("1", "ml") / Decimal(4) == Quantity.of("0.25", "ml")

    def test_float_scalar_refused(self) -> None:
        with pytest.raises(TypeError):
            Quantity.of("1", "ml") * 0.5  # ty: ignore[unsupported-operator]

    def test_add_and_subtract_align_units(self) -> None:
        assert Quantity.of("1", "mg") + Quantity.of("500", "µg") == Quantity.of("1.5", "mg")
        assert Quantity.of("50", "ml") - Quantity.of("2", "ml") == Quantity.of("48", "ml")

    def test_add_incompatible(self) -> None:
        with pytest.raises(IncompatibleUnitError):
            Quantity.of("1", "mg") + Quantity.of("1", "ml")

    def test_compare_with_non_quantity(self) -> None:
        assert Quantity.of("1", "ml") != Decimal(1)
        with pytest.raises(TypeError):
            Quantity.of("1", "ml") + Decimal(1)  # ty: ignore[unsupported-operator]

    def test_division_to_dimensionless(self) -> None:
        ratio = Quantity.of("1", "mg") / Quantity.of("500", "µg")
        assert ratio.symbol == "1"
        assert ratio.value == Decimal(2)

    def test_division_by_zero_raises(self) -> None:
        with pytest.raises(ArithmeticError):
            Quantity.of("1", "mg") / Quantity.of("0", "ml")

    def test_ordering_and_hash(self) -> None:
        assert Quantity.of("1", "mg") > Quantity.of("999", "µg")
        assert hash(Quantity.of("1", "mg")) == hash(Quantity.of("1000", "µg"))
        assert len({Quantity.of("1", "mg"), Quantity.of("1000.0", "µg")}) == 1

    def test_is_positive(self) -> None:
        assert Quantity.of("0.01", "ml/h").is_positive()
        assert not Quantity.of("0", "ml/h").is_positive()


SAME_DIMENSION_GROUPS = [
    ["ng/kg/min", "µg/kg/min", "mg/kg/min", "µg/kg/h", "mg/kg/h", "mg/kg/d", "ng/kg/h"],
    ["ng/ml", "µg/ml", "mg/ml"],
    ["ng", "µg", "mg", "g"],
    ["mg/h", "µg/min", "mg/d"],
]


@given(
    value=st.decimals(min_value=Decimal("1E-6"), max_value=Decimal("1E+6"), places=6),
    group=st.sampled_from(SAME_DIMENSION_GROUPS),
    data=st.data(),
)
def test_round_trip_conversion(value: Decimal, group: list[str], data: st.DataObject) -> None:
    """A round trip is exact where the value has a finite decimal, otherwise exact to 30 digits."""
    source = data.draw(st.sampled_from(group))
    target = data.draw(st.sampled_from(group))
    q = Quantity.of(value, source)
    back = q.to(target).to(source)
    assert abs(back.value - q.value) <= q.value.scaleb(-30)


def test_conversion_through_a_day_is_exact() -> None:
    assert Quantity.of("1", "µg/min").to("mg/d").to("µg/min") == Quantity.of("1", "µg/min")


def test_grams_in_the_weight_field_are_body_grams() -> None:
    grams = Quantity.of("760", "g", Role.WEIGHT)
    assert grams == Quantity.of("0.76", "kg")
    assert grams.has_role(Role.WEIGHT)


def test_grams_without_a_role_stay_drug_grams() -> None:
    assert not parse_unit("g").is_compatible(parse_unit("kg"))


def test_weight_role_refuses_other_units() -> None:
    with pytest.raises(UnknownUnitError):
        parse_unit("mg", Role.WEIGHT)


def test_weight_in_grams_multiplies_with_a_per_kg_dose() -> None:
    amount = (Quantity.of("0.02", "µg/kg/min") * Quantity.of("2400", "g", Role.WEIGHT)).to("µg/min")
    assert amount == Quantity.of("0.048", "µg/min")


@pytest.mark.parametrize("symbol", ["min", "h"])
def test_duration_role(symbol: str) -> None:
    assert Quantity.of("2", symbol, Role.DURATION).has_role(Role.DURATION)


def test_days_are_not_a_duration_here() -> None:
    assert not Quantity.of("1", "d").has_role(Role.DURATION)
