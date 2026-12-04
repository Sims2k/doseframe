"""Preparation schemes: structural rules, validation, stock strengths (spec Sections 4.3, 4.4)."""

from __future__ import annotations

from dataclasses import replace

import pytest
from support import ADRENALINE_1MG, INSULIN_U100, q

from doseframe.calculation import StructuralError
from doseframe.findings import Severity
from doseframe.protocols import (
    IndividualPreparationScheme,
    InfusionScheme,
    SingleDoseScheme,
    StandardConcentrationScheme,
    StepKind,
    StockSolution,
    TwoStepPreparationScheme,
    Workflow,
    default_schemes,
)
from doseframe.units import Quantity, UnitError, UnitRoleError, unit


def test_the_three_default_schemes_are_infusions(
    example_a_scheme: StandardConcentrationScheme,
    example_b_scheme: IndividualPreparationScheme,
    example_e_scheme: TwoStepPreparationScheme,
) -> None:
    for scheme in (example_a_scheme, example_b_scheme, example_e_scheme):
        assert isinstance(scheme, InfusionScheme)
        assert scheme.workflow is Workflow.INFUSION


class TestStockStrengths:
    def test_withdrawal_follows_the_chosen_strength(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        """AT-09: same calculation, different stock: the withdrawal volume changes."""
        strong, weak = example_a_scheme.stock_solutions
        draw_strong = example_a_scheme.prepare(q("2.4", "kg"), strong).steps[0]
        draw_weak = example_a_scheme.prepare(q("2.4", "kg"), weak).steps[0]
        assert str(draw_strong.volume) == "1.5 ml"
        assert str(draw_weak.volume) == "15 ml"
        assert example_a_scheme.prepare(q("2.4", "kg"), weak).stock is weak

    def test_unknown_stock_is_refused(self, example_a_scheme: StandardConcentrationScheme) -> None:
        other = StockSolution("Adrenalin 10 mg/10 ml", q("1", "mg/ml"))
        with pytest.raises(StructuralError) as err:
            example_a_scheme.prepare(q("2.4", "kg"), other)
        assert err.value.code == "unknown_stock"

    def test_lookup_by_label(self, example_a_scheme: StandardConcentrationScheme) -> None:
        assert example_a_scheme.stock(ADRENALINE_1MG.label) is ADRENALINE_1MG
        with pytest.raises(StructuralError):
            example_a_scheme.stock("unknown")

    def test_two_step_refuses_unknown_stock(
        self, example_e_scheme: TwoStepPreparationScheme
    ) -> None:
        with pytest.raises(StructuralError):
            example_e_scheme.prepare(q("3", "kg"), StockSolution("U40", q("40", "IU/ml")))


class TestStructuralRules:
    def test_overdraw_blocks(self, example_b_scheme: IndividualPreparationScheme) -> None:
        """0.3 mg/kg from 1 mg/ml for 200 kg would need 60 ml in a 50 ml syringe."""
        with pytest.raises(StructuralError) as err:
            example_b_scheme.prepare(q("200", "kg"), example_b_scheme.stock_solutions[0])
        assert err.value.code == "overdraw"

    def test_undiluted_is_allowed(self) -> None:
        """Drawing exactly the final volume is a pure ("pur") syringe, not an error."""
        scheme = StandardConcentrationScheme(
            drug_amount=q("100", "mg"),
            final_volume=q("50", "ml"),
            diluent="none",
            stock_solutions=(StockSolution("Midazolam 2 mg/ml", q("2", "mg/ml")),),
        )
        prep = scheme.prepare(q("4", "kg"), scheme.stock_solutions[0])
        assert [s.kind for s in prep.steps] == [StepKind.DRAW]
        assert prep.final_concentration == q("2", "mg/ml")

    def test_two_step_overdraw(self, example_e_scheme: TwoStepPreparationScheme) -> None:
        with pytest.raises(StructuralError) as err:
            example_e_scheme.prepare(q("150", "kg"), example_e_scheme.stock_solutions[0])
        assert err.value.code == "overdraw"

    @pytest.mark.parametrize("weight", ["0", "-1"])
    def test_weight_must_be_positive(
        self, example_a_scheme: StandardConcentrationScheme, weight: str
    ) -> None:
        with pytest.raises(StructuralError) as err:
            example_a_scheme.prepare(q(weight, "kg"), ADRENALINE_1MG)
        assert err.value.code == "not_positive"

    def test_weight_must_be_kg(self, example_a_scheme: StandardConcentrationScheme) -> None:
        with pytest.raises(StructuralError) as err:
            example_a_scheme.prepare(q("2400", "g"), ADRENALINE_1MG)
        assert err.value.code == "unit_role"

    def test_zero_dose_is_not_a_calculation(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        with pytest.raises(StructuralError):
            example_a_scheme.create_calculation().dose_to_rate(q("0", "µg/kg/min"), q("2.4", "kg"))

    def test_dose_in_the_wrong_role(self, example_a_scheme: StandardConcentrationScheme) -> None:
        with pytest.raises(UnitRoleError):
            example_a_scheme.create_calculation().dose_to_rate(q("0.3", "mg/kg"), q("2.4", "kg"))

    def test_rate_must_be_ml_per_hour(self, example_a_scheme: StandardConcentrationScheme) -> None:
        with pytest.raises(UnitRoleError):
            example_a_scheme.create_calculation().rate_to_dose(
                q("1", "ml"), q("2.4", "kg"), unit("µg/kg/min")
            )

    def test_concentration_override(self, example_a_scheme: StandardConcentrationScheme) -> None:
        """Reverse check with a label of 300 µg/ml instead of 30 µg/ml: ten times the dose."""
        dose = example_a_scheme.create_calculation().rate_to_dose(
            q("0.1", "ml/h"), q("2.4", "kg"), unit("µg/kg/min"), q("300", "µg/ml")
        )
        assert dose.value.value.quantize(q("1", "ml").value.scaleb(-5)) == q("0.20833", "ml").value

    def test_insulin_dose_against_mass_concentration_is_refused(self) -> None:
        """AT-03: an IU dose with a mg/ml syringe gives no result."""
        from doseframe.calculation import dose_to_rate, rate_to_dose  # noqa: PLC0415
        from doseframe.units import IncompatibleUnitError  # noqa: PLC0415

        with pytest.raises(IncompatibleUnitError):
            dose_to_rate(q("0.1", "IU/kg/h"), q("3", "kg"), q("1", "mg/ml"))
        with pytest.raises(IncompatibleUnitError):
            rate_to_dose(q("1", "ml/h"), q("3", "kg"), q("1", "mg/ml"), unit("IU/kg/h"))

    def test_stock_that_does_not_fit_the_amount(self) -> None:
        scheme = StandardConcentrationScheme(
            drug_amount=q("50", "IU"),
            final_volume=q("50", "ml"),
            diluent="NaCl 0.9 %",
            stock_solutions=(StockSolution("wrong", q("1", "mg/ml")),),
        )
        with pytest.raises(StructuralError) as err:
            scheme.prepare(q("3", "kg"), scheme.stock_solutions[0])
        assert err.value.code == "stock_does_not_match"


class TestValidation:
    def test_valid_schemes_have_no_findings(
        self,
        example_a_scheme: StandardConcentrationScheme,
        example_b_scheme: IndividualPreparationScheme,
        example_e_scheme: TwoStepPreparationScheme,
    ) -> None:
        assert example_a_scheme.validate() == []
        assert example_b_scheme.validate() == []
        assert example_e_scheme.validate() == []

    def test_missing_texts_and_stocks(self, example_a_scheme: StandardConcentrationScheme) -> None:
        broken = replace(example_a_scheme, diluent=" ", stock_solutions=())
        codes = {f.code for f in broken.validate()}
        assert codes == {"missing_field"}
        assert all(f.severity is Severity.BLOCK for f in broken.validate())

    def test_duplicate_and_unnamed_stock(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        stock = StockSolution("", q("1", "mg/ml"))
        broken = replace(example_a_scheme, stock_solutions=(stock, stock))
        codes = [f.code for f in broken.validate()]
        assert "duplicate_stock" in codes
        assert "missing_field" in codes

    def test_wrong_units_and_values(self, example_a_scheme: StandardConcentrationScheme) -> None:
        broken = replace(
            example_a_scheme,
            drug_amount=q("1.5", "mg/kg"),
            final_volume=q("0", "ml"),
            concentration_unit=unit("ml/h"),
        )
        findings = broken.validate()
        assert {(f.code, f.params.get("field")) for f in findings} == {
            ("unit_role", "drug_amount"),
            ("not_positive", "final_volume"),
            ("unit_role", "concentration_unit"),
        }

    def test_overdraw_with_a_weak_stock(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        weak = StockSolution("0.01 mg/ml", q("0.01", "mg/ml"))
        findings = replace(example_a_scheme, stock_solutions=(weak,)).validate()
        assert [f.code for f in findings] == ["overdraw"]

    def test_stock_must_fit_the_drug_unit(
        self, example_b_scheme: IndividualPreparationScheme
    ) -> None:
        findings = replace(example_b_scheme, stock_solutions=(INSULIN_U100,)).validate()
        assert [f.code for f in findings] == ["stock_does_not_match"]

    def test_individual_reference_rate_unit(
        self, example_b_scheme: IndividualPreparationScheme
    ) -> None:
        findings = replace(example_b_scheme, reference_rate=q("1", "ml")).validate()
        assert [(f.code, f.params["field"]) for f in findings] == [("unit_role", "reference_rate")]

    def test_individual_stock_mismatch(self, example_b_scheme: IndividualPreparationScheme) -> None:
        scheme = replace(example_b_scheme, preparation_factor=q("0.3", "IU/kg"))
        assert [f.code for f in scheme.validate()] == ["stock_does_not_match"]

    def test_standard_with_mismatched_stock(
        self, example_a_scheme: StandardConcentrationScheme
    ) -> None:
        findings = replace(example_a_scheme, stock_solutions=(INSULIN_U100,)).validate()
        assert [f.code for f in findings] == ["stock_does_not_match"]

    def test_two_step_needs_exactly_one_product(
        self, example_e_scheme: TwoStepPreparationScheme
    ) -> None:
        other = StockSolution("Insulin U40", q("40", "IU/ml"))
        findings = replace(example_e_scheme, stock_solutions=(INSULIN_U100, other)).validate()
        assert [f.code for f in findings] == ["two_step_single_stock"]

    def test_two_step_field_checks(self, example_e_scheme: TwoStepPreparationScheme) -> None:
        broken = replace(
            example_e_scheme,
            dilution_diluent_volume=q("9", "mg"),
            intermediate_diluent="",
            reference_rate=q("-1", "ml/h"),
        )
        assert {f.params.get("field") for f in broken.validate()} == {
            "dilution_diluent_volume",
            "intermediate_diluent",
            "reference_rate",
        }

    def test_two_step_stock_mismatch(self, example_e_scheme: TwoStepPreparationScheme) -> None:
        mg_stock = StockSolution("1 mg/ml", q("1", "mg/ml"))
        findings = replace(example_e_scheme, stock_solutions=(mg_stock,)).validate()
        assert [f.code for f in findings] == ["stock_does_not_match"]

    def test_two_step_without_shelf_life_note(
        self, example_e_scheme: TwoStepPreparationScheme
    ) -> None:
        scheme = replace(example_e_scheme, shelf_life_note="")
        assert scheme.prepare(q("3", "kg"), INSULIN_U100).shelf_life_note is None


def test_scheme_keys_are_unique() -> None:
    keys = [
        StandardConcentrationScheme.key,
        IndividualPreparationScheme.key,
        TwoStepPreparationScheme.key,
    ]
    assert len(set(keys)) == 3


def test_scheme_registry() -> None:
    from doseframe.protocols import SchemeRegistry, default_schemes  # noqa: PLC0415

    registry = default_schemes()
    assert registry.get("two_step_preparation") is TwoStepPreparationScheme
    assert registry.keys() == {
        "standard_concentration",
        "individual_preparation",
        "two_step_preparation",
        "single_dose",
    }
    with pytest.raises(StructuralError):
        registry.get("bsa")
    with pytest.raises(ValueError, match="already"):
        registry.register(StandardConcentrationScheme)
    assert SchemeRegistry().keys() == frozenset()


AMPICILLIN = StockSolution("Ampicillin 100 mg/ml (fictitious)", q("100", "mg/ml"))


def ampicillin_scheme(doses: object = 3) -> SingleDoseScheme:
    return SingleDoseScheme(
        diluent="Aqua ad inj.",
        stock_solutions=(AMPICILLIN,),
        doses_per_day=doses,  # ty: ignore[invalid-argument-type]
    )


def test_prepare_dose_draws_neat() -> None:
    p = ampicillin_scheme().prepare_dose(q("110", "mg"), AMPICILLIN)
    assert p.volume == q("1.1", "ml")
    assert [s.kind for s in p.steps] == [StepKind.DRAW]


@pytest.mark.parametrize("amount", [q("0", "mg"), q("-5", "mg"), q("1", "ml"), q("5", "IU")])
def test_prepare_dose_refuses_bad_amounts(amount: Quantity) -> None:
    with pytest.raises((StructuralError, UnitError)):
        ampicillin_scheme().prepare_dose(amount, AMPICILLIN)


@pytest.mark.parametrize("doses", [0, -1, True, 2.5, "3"])
def test_doses_per_day_must_be_a_positive_integer(doses: object) -> None:
    assert "doses_per_day" in {f.params.get("field") for f in ampicillin_scheme(doses).validate()}


def test_the_registry_knows_the_single_dose_scheme() -> None:
    assert default_schemes().get("single_dose") is SingleDoseScheme
