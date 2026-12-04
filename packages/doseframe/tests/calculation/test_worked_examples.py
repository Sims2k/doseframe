"""Worked examples A to E (spec Section 4.5, acceptance test AT-01). Fictitious test data."""

from __future__ import annotations

from decimal import Decimal

from support import q

from doseframe.calculation import StandardConcentrationStrategy, dose_to_rate
from doseframe.protocols import (
    IndividualPreparationScheme,
    StandardConcentrationScheme,
    StepKind,
    StockSolution,
    TwoStepPreparationScheme,
)
from doseframe.units import unit


class TestExampleA:
    """Standard concentration: 2.4 kg, 30 µg/ml, 0.02 µg/kg/min."""

    def test_rate(self, example_a_scheme: StandardConcentrationScheme) -> None:
        strategy = example_a_scheme.create_calculation()
        rate = strategy.dose_to_rate(q("0.02", "µg/kg/min"), q("2.4", "kg"))
        assert str(rate.value) == "0.096 ml/h"

    def test_never_the_old_wrong_value(self, example_a_scheme: StandardConcentrationScheme) -> None:
        rate = example_a_scheme.create_calculation().dose_to_rate(
            q("0.02", "µg/kg/min"), q("2.4", "kg")
        )
        assert rate.value != q("0.24", "ml/h")

    def test_calculation_path(self, example_a_scheme: StandardConcentrationScheme) -> None:
        rate = example_a_scheme.create_calculation().dose_to_rate(
            q("0.02", "µg/kg/min"), q("2.4", "kg")
        )
        assert [(s.key, str(s.result)) for s in rate.steps] == [
            ("dose_for_weight", "0.048 µg/min"),
            ("per_hour", "2.88 µg/h"),
            ("to_volume", "0.096 ml/h"),
        ]

    def test_dose_at_setting(self, example_a_scheme: StandardConcentrationScheme) -> None:
        strategy = example_a_scheme.create_calculation()
        dose = strategy.rate_to_dose(q("0.10", "ml/h"), q("2.4", "kg"), unit("µg/kg/min"))
        assert dose.value.symbol == "µg/kg/min"
        assert dose.value.value.quantize(Decimal("1E-6")) == Decimal("0.020833")
        deviation = (dose.value.value - Decimal("0.02")) / Decimal("0.02") * 100
        assert deviation.quantize(Decimal("0.0001")) == Decimal("4.1667")

    def test_concentration_and_preparation(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        assert str(example_a_scheme.final_concentration) == "30 µg/ml"
        prep = example_a_scheme.prepare(q("2.4", "kg"), example_a_scheme.stock_solutions[0])
        assert [(s.kind, str(s.volume)) for s in prep.steps] == [
            (StepKind.DRAW, "1.5 ml"),
            (StepKind.FILL_UP, "48.5 ml"),
        ]
        assert str(prep.final_concentration) == "30 µg/ml"

    def test_same_syringe_for_every_weight(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        stock = example_a_scheme.stock_solutions[0]
        light = example_a_scheme.prepare(q("0.6", "kg"), stock)
        heavy = example_a_scheme.prepare(q("9.9", "kg"), stock)
        assert light == heavy


class TestExampleB:
    """Individual preparation: 0.3 mg/kg ad 50 ml."""

    def test_three_kg(self, example_b_scheme: IndividualPreparationScheme) -> None:
        prep = example_b_scheme.prepare(q("3", "kg"), example_b_scheme.stock_solutions[0])
        assert str(prep.drug_amount) == "0.9 mg"
        assert prep.final_concentration == q("18", "µg/ml")
        dose = example_b_scheme.create_calculation().rate_to_dose(
            q("1", "ml/h"), q("3", "kg"), unit("µg/kg/min")
        )
        assert dose.value == q("0.1", "µg/kg/min")

    def test_thirty_kg_gives_the_same_dose(
        self, example_b_scheme: IndividualPreparationScheme
    ) -> None:
        prep = example_b_scheme.prepare(q("30", "kg"), example_b_scheme.stock_solutions[0])
        assert str(prep.drug_amount) == "9 mg"
        dose = example_b_scheme.create_calculation().rate_to_dose(
            q("1", "ml/h"), q("30", "kg"), unit("µg/kg/min")
        )
        assert dose.value == q("0.1", "µg/kg/min")

    def test_reference_dose_is_derived(self, example_b_scheme: IndividualPreparationScheme) -> None:
        reference = example_b_scheme.reference_dose()
        assert reference is not None
        assert reference.to("µg/kg/min") == q("0.1", "µg/kg/min")

    def test_dose_to_rate(self, example_b_scheme: IndividualPreparationScheme) -> None:
        rate = example_b_scheme.create_calculation().dose_to_rate(
            q("0.1", "µg/kg/min"), q("3", "kg")
        )
        assert rate.value == q("1", "ml/h")
        assert [s.key for s in rate.steps] == ["dose_for_weight", "per_hour", "to_volume"]


class TestExampleC:
    def test_fill_up_to_final_volume(self) -> None:
        """2 mg from 1 mg/ml ad 50 ml: draw 2 ml, add 48 ml."""
        scheme = StandardConcentrationScheme(
            drug_amount=q("2", "mg"),
            final_volume=q("50", "ml"),
            diluent="NaCl 0.9 %",
            stock_solutions=(StockSolution("1 mg/ml", q("1", "mg/ml")),),
        )
        prep = scheme.prepare(q("5", "kg"), scheme.stock_solutions[0])
        assert [str(s.volume) for s in prep.steps] == ["2 ml", "48 ml"]
        assert str(prep.final_volume) == "50 ml"
        assert str(prep.drawn_volume) == "2 ml"


class TestExampleD:
    def test_absolute_dose_needs_no_weight_factor(self) -> None:
        """2 mg/ml, 1 mg/h: 0.5 ml/h, for any weight."""
        strategy = StandardConcentrationStrategy(q("2", "mg/ml"))
        for weight in ("0.5", "70"):
            rate = strategy.dose_to_rate(q("1", "mg/h"), q(weight, "kg"))
            assert str(rate.value) == "0.5 ml/h"
            assert [s.key for s in rate.steps] == ["to_volume"]
        back = strategy.rate_to_dose(q("0.5", "ml/h"), q("70", "kg"), unit("mg/h"))
        assert back.value == q("1", "mg/h")
        assert "per_weight" not in [s.key for s in back.steps]


class TestExampleE:
    """Two-step preparation: U100 insulin 1 + 9 ml = 10 IU/ml, 5 IU/kg ad 50 ml, 3 kg."""

    def test_preparation(self, example_e_scheme: TwoStepPreparationScheme) -> None:
        prep = example_e_scheme.prepare(q("3", "kg"), example_e_scheme.stock_solutions[0])
        assert prep.intermediate_concentration == q("10", "IU/ml")
        assert str(prep.drug_amount) == "15 IU"
        assert [(s.kind, str(s.volume)) for s in prep.steps] == [
            (StepKind.DILUTE, "1 ml"),
            (StepKind.DILUTE, "9 ml"),
            (StepKind.DRAW, "1.5 ml"),
            (StepKind.FILL_UP, "48.5 ml"),
        ]
        assert str(prep.final_concentration) == "0.3 IU/ml"
        assert prep.shelf_life_note == "Stock solution: 24 h in the fridge (fictitious)"

    def test_dose_at_one_ml_per_hour(self, example_e_scheme: TwoStepPreparationScheme) -> None:
        dose = example_e_scheme.create_calculation().rate_to_dose(
            q("1", "ml/h"), q("3", "kg"), unit("IU/kg/h")
        )
        assert dose.value == q("0.1", "IU/kg/h")

    def test_calculation_path_names_the_stock(
        self, example_e_scheme: TwoStepPreparationScheme
    ) -> None:
        concentration = example_e_scheme.create_calculation().concentration_for(q("3", "kg"))
        assert [(s.key, str(s.result)) for s in concentration.steps] == [
            ("drug_amount", "15 IU"),
            ("stock_volume", "1.5 ml"),
            ("final_concentration", "0.3 IU/ml"),
        ]

    def test_reference_dose(self, example_e_scheme: TwoStepPreparationScheme) -> None:
        assert example_e_scheme.reference_dose() == q("0.1", "IU/kg/h")


def test_shared_relation_directly() -> None:
    assert dose_to_rate(q("1", "mg/h"), q("1", "kg"), q("2", "mg/ml")).value == q("0.5", "ml/h")


def test_reference_dose_absent_without_reference_rate(
    example_b_scheme: IndividualPreparationScheme, example_e_scheme: TwoStepPreparationScheme
) -> None:
    from dataclasses import replace  # noqa: PLC0415

    assert replace(example_b_scheme, reference_rate=None).reference_dose() is None
    assert replace(example_e_scheme, reference_rate=None).reference_dose() is None
