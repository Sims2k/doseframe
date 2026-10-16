"""Validation of version content: what guard G1 checks (spec Sections 7.1, 7.2)."""

from __future__ import annotations

from dataclasses import replace

from support import CASE_A, CASE_A_REVERSE, ROUNDING_KEYS, adrenaline_content, q

from doseframe.findings import Severity
from doseframe.protocols import (
    CaseDirection,
    IndividualPreparationScheme,
    Limit,
    LimitTarget,
    ReferenceCase,
    StockSolution,
    WeightScope,
    usual_range,
)
from doseframe.protocols.device import Range
from doseframe.units import Quantity, Role, unit

WARN = Limit(
    LimitTarget.DOSE,
    Severity.WARN,
    "usual",
    lower=q("0.01", "µg/kg/min"),
    upper=q("1", "µg/kg/min"),
)
BLOCK = Limit(LimitTarget.DOSE, Severity.BLOCK, "hard", upper=q("2", "µg/kg/min"))
GRAMS = Quantity.of("2400", "g", Role.WEIGHT)


def codes(**changes: object) -> list[str]:
    return [f.code for f in adrenaline_content(**changes).validate(ROUNDING_KEYS)]


def test_valid_content() -> None:
    assert codes() == []


def test_review_date_is_required() -> None:
    assert codes(review_due=None) == ["missing_field"]


def test_dose_unit_must_be_a_dose() -> None:
    assert codes(dose_unit=unit("mg/kg"), reference_cases=(CASE_A,))[0] == "unit_role"


def test_dose_unit_must_fit_the_stock() -> None:
    found = codes(dose_unit=unit("IU/kg/h"))
    assert found[0] == "dose_unit_does_not_match_stock"


def test_weight_scope() -> None:
    assert "invalid_weight_scope" in codes(weight_scope=WeightScope(q("10", "kg"), q("5", "kg")))
    assert "invalid_weight_scope" in codes(weight_scope=WeightScope(q("1", "mg"), None))


class TestLimits:
    def limit_codes(self, limit: Limit) -> list[str]:
        return codes(limits=(limit,))

    def test_justification_required(self) -> None:
        limit = Limit(LimitTarget.DOSE, Severity.WARN, " ", upper=q("1", "µg/kg/min"))
        assert self.limit_codes(limit) == ["limit_without_justification"]

    def test_info_is_not_a_limit(self) -> None:
        limit = Limit(LimitTarget.DOSE, Severity.INFO, "x", upper=q("1", "µg/kg/min"))
        assert self.limit_codes(limit) == ["limit_severity"]

    def test_needs_a_bound(self) -> None:
        assert self.limit_codes(Limit(LimitTarget.RATE, Severity.WARN, "x")) == [
            "limit_without_bound"
        ]

    def test_unit_must_fit_the_target(self) -> None:
        limit = Limit(LimitTarget.RATE, Severity.WARN, "x", upper=q("1", "µg/kg/min"))
        assert self.limit_codes(limit) == ["limit_unit_mismatch"]

    def test_bounds_in_order(self) -> None:
        limit = Limit(
            LimitTarget.WITHDRAWAL_VOLUME,
            Severity.BLOCK,
            "x",
            lower=q("2", "ml"),
            upper=q("1", "ml"),
        )
        assert self.limit_codes(limit) == ["limit_bounds_reversed"]

    def test_dose_limit_in_another_unit_of_the_same_dimension(self) -> None:
        usual = Limit(
            LimitTarget.DOSE,
            Severity.WARN,
            "x",
            lower=q("1", "µg/kg/h"),
            upper=q("60", "µg/kg/h"),
        )
        assert codes(limits=(usual, BLOCK)) == []


class TestReferenceCases:
    def test_at_least_one(self) -> None:
        assert codes(reference_cases=()) == ["no_reference_case"]

    def test_failed_case(self) -> None:
        wrong = replace(CASE_A, expected=q("0.24", "ml/h"))
        content = adrenaline_content(reference_cases=(wrong,))
        findings = content.validate(ROUNDING_KEYS)
        assert [f.code for f in findings] == ["reference_case_failed"]
        assert findings[0].params["computed"] == "0.096 ml/h"

    def test_precision_follows_the_expected_value(self) -> None:
        """0.0208 is checked to four places; 0.021 to three."""
        for expected, passes in [
            ("0.0208", True),
            ("0.021", True),
            ("0.019", False),
            ("0.0209", False),
        ]:
            case = ReferenceCase(
                CaseDirection.RATE_TO_DOSE,
                q("2.4", "kg"),
                q("0.10", "ml/h"),
                q(expected, "µg/kg/min"),
            )
            assert case.evaluate(adrenaline_content().scheme, unit("µg/kg/min")).passed is passes

    def test_case_outside_the_scope(self) -> None:
        heavy = replace(CASE_A, weight=q("12", "kg"), expected=q("0.48", "ml/h"))
        assert codes(reference_cases=(heavy,)) == ["reference_case_out_of_scope"]

    def test_case_units(self) -> None:
        per_hour = replace(CASE_A, input=q("1.2", "µg/kg/h"))
        assert codes(reference_cases=(per_hour,)) == ["reference_case_units"]

    def test_case_that_cannot_compute(self) -> None:
        overdraw_scheme = IndividualPreparationScheme(
            preparation_factor=q("0.3", "mg/kg"),
            final_volume=q("50", "ml"),
            diluent="NaCl",
            stock_solutions=(StockSolution("1 mg/ml", q("1", "mg/ml")),),
        )
        case = ReferenceCase(
            CaseDirection.DOSE_TO_RATE, q("3", "kg"), q("0", "µg/kg/min"), q("1", "ml/h")
        )
        result = case.evaluate(overdraw_scheme, unit("µg/kg/min"))
        assert not result.passed
        assert result.computed is None
        assert result.error

    def test_evaluate_cases(self) -> None:
        assert [r.passed for r in adrenaline_content().evaluate_cases()] == [True, True]


def test_the_fixture_passes() -> None:
    assert codes() == []


def test_open_weight_scope_is_refused() -> None:  # AT-18
    assert "weight_scope_open" in codes(weight_scope=WeightScope(None, q("10", "kg")))
    assert "weight_scope_open" in codes(weight_scope=WeightScope(q("0.3", "kg"), None))


def test_stored_scope_weights_are_kg() -> None:
    scope = WeightScope(Quantity.of("300", "g", Role.WEIGHT), q("10", "kg"))
    assert "weight_unit_not_kg" in codes(weight_scope=scope)


def test_stored_reference_weights_are_kg() -> None:  # P-07
    cases = (replace(CASE_A, weight=GRAMS), CASE_A_REVERSE)
    assert "weight_unit_not_kg" in codes(reference_cases=cases)


def test_usual_range_needs_exactly_one_two_sided_warn_limit() -> None:  # AT-18
    one_sided = Limit(LimitTarget.DOSE, Severity.WARN, "x", upper=q("1", "µg/kg/min"))
    assert "usual_range_missing" in codes(limits=(one_sided, BLOCK))
    assert "usual_range_missing" in codes(limits=(WARN, WARN, BLOCK))
    assert "usual_range_missing" in codes(limits=(BLOCK,))


def test_an_upper_hard_limit_is_required() -> None:  # AT-18
    lower_block = Limit(LimitTarget.DOSE, Severity.BLOCK, "x", lower=q("0.001", "µg/kg/min"))
    assert "dose_upper_block_missing" in codes(limits=(WARN, lower_block))


def test_usual_range_must_lie_within_the_hard_limits() -> None:
    wide = Limit(
        LimitTarget.DOSE,
        Severity.WARN,
        "x",
        lower=q("0.01", "µg/kg/min"),
        upper=q("3", "µg/kg/min"),
    )
    assert "usual_range_outside_limits" in codes(limits=(wide, BLOCK))


def test_usual_units_must_fit_the_dose_unit() -> None:
    assert "usual_unit_invalid" in codes(usual_dose_units=(unit("IU/kg/h"),))
    assert "usual_unit_invalid" in codes(
        usual_dose_units=(unit("µg/kg/h"), unit("ng/kg/min"), unit("mg/kg/d"), unit("µg/kg/d"))
    )
    assert codes(usual_dose_units=(unit("µg/kg/h"),)) == []


def test_usual_range_reads_the_warn_limit() -> None:
    assert usual_range((WARN, BLOCK)) == Range(q("0.01", "µg/kg/min"), q("1", "µg/kg/min"))
    assert usual_range((BLOCK,)) is None
