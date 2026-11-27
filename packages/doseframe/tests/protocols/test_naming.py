"""The standard protocol name (V3-12): generated from content, always all parts, fixed order."""

from __future__ import annotations

from support import q

from doseframe.protocols import (
    DeviceProfile,
    IndividualPreparationScheme,
    Range,
    SingleDoseScheme,
    StandardConcentrationScheme,
    StockSolution,
    TwoStepPreparationScheme,
    WeightScope,
    describe_weight,
    title_of,
)

PLAUSIBLE = WeightScope(q("0.3", "kg"), q("150", "kg"))
SYRINGE_1 = DeviceProfile("s1", "Spritze 1 ml", q("0.01", "ml"), Range(None, q("1", "ml")))


def scope(lower: str | None, upper: str | None) -> WeightScope:
    return WeightScope(q(lower, "kg") if lower else None, q(upper, "kg") if upper else None)


class TestInfusionNames:
    def test_standard_concentration_names_strength_carrier_and_weight(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        title = title_of("Adrenalin", example_a_scheme, scope("0.3", "10"), None)
        assert title.shown_with(PLAUSIBLE).text() == "Adrenalin 30 µg/ml · G 5 % · < 10 kg"

    def test_per_kg_schemes_name_the_strength_per_kg(
        self,
        example_b_scheme: IndividualPreparationScheme,
        example_e_scheme: TwoStepPreparationScheme,
    ) -> None:
        insulin = title_of("Insulin", example_e_scheme, PLAUSIBLE, None).shown_with(PLAUSIBLE)
        assert insulin.text() == "Insulin 0,1 IU/kg/ml · NaCl 0.9 % · alle Gewichte"
        drug_b = title_of("B", example_b_scheme, PLAUSIBLE, None)
        assert drug_b.strength == q("0.006", "mg/kg/ml")

    def test_the_addition_follows_and_never_replaces_the_generated_part(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        title = title_of("Adrenalin", example_a_scheme, scope("10", None), None, " Arterie ")
        assert title.text() == "Adrenalin 30 µg/ml · G 5 % · ≥ 10 kg · Arterie"

    def test_two_strengths_of_one_drug_get_different_names(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        stronger = StandardConcentrationScheme(
            drug_amount=q("15", "mg"),
            final_volume=example_a_scheme.final_volume,
            diluent=example_a_scheme.diluent,
            stock_solutions=example_a_scheme.stock_solutions,
            concentration_unit=example_a_scheme.concentration_unit,
        )
        weak = title_of("Adrenalin", example_a_scheme, PLAUSIBLE, None)
        strong = title_of("Adrenalin", stronger, PLAUSIBLE, None)
        assert weak.identity != strong.identity
        assert "300 µg/ml" in strong.text()


class TestSingleDoseNames:
    def test_a_single_dose_names_the_syringe_instead_of_the_carrier(self) -> None:
        scheme = SingleDoseScheme(
            diluent="Aqua ad inj.",
            stock_solutions=(StockSolution("Ampicillin 100 mg/ml", q("100", "mg/ml")),),
            doses_per_day=3,
        )
        title = title_of("Ampicillin", scheme, scope("0.3", "1"), SYRINGE_1).shown_with(PLAUSIBLE)
        assert title.text() == "Ampicillin 100 mg/ml · 1-ml-Spritze · < 1 kg"
        assert title.carrier is None


class TestWeightRange:
    def test_the_half_open_range_reads_without_overlap(self) -> None:
        assert describe_weight(scope(None, "10")) == "< 10 kg"
        assert describe_weight(scope("10", None)) == "≥ 10 kg"
        assert describe_weight(scope("1", "10")) == "1 bis < 10 kg"
        assert describe_weight(scope(None, None)) == "alle Gewichte"

    def test_only_bounds_equal_to_the_plausible_range_are_shown_as_open(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        title = title_of("A", example_a_scheme, scope("0.3", "150"), None)
        assert title.shown_with(PLAUSIBLE).weight == WeightScope()
        assert title.weight == scope("0.3", "150"), "the stored bounds stay"
        inner = title_of("A", example_a_scheme, scope("1", "150"), None).shown_with(PLAUSIBLE)
        assert describe_weight(inner.weight) == "≥ 1 kg"

    def test_an_equal_bound_written_differently_counts_as_the_plausible_bound(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        written = WeightScope(q("0.30", "kg"), q("10", "kg"))
        shown = title_of("A", example_a_scheme, written, None).shown_with(PLAUSIBLE)
        assert describe_weight(shown.weight) == "< 10 kg"
