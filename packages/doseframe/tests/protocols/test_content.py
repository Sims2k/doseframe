"""Validation of version content: what guard G1 checks (spec Sections 7.1, 7.2)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import Any

import pytest
from support import (
    AMPICILLIN_100,
    AMPICILLIN_CASE,
    CASE_A,
    CASE_A_REVERSE,
    ROUNDING_KEYS,
    SYRINGE_2ML,
    adrenaline_content,
    ampicillin_content,
    q,
)

from doseframe.findings import Severity
from doseframe.protocols import (
    CaseDirection,
    IndividualPreparationScheme,
    Limit,
    LimitTarget,
    ReferenceCase,
    StockSolution,
    WeightScope,
    Workflow,
    usual_range,
)
from doseframe.protocols.device import Range
from doseframe.protocols.single_dose import SingleDoseSetup
from doseframe.rounding import NearestStepRounding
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


SETUP = SingleDoseSetup(NearestStepRounding(floor_one_step=False), SYRINGE_2ML)


def sd_codes(setup: SingleDoseSetup | None = SETUP, **changes: Any) -> set[str]:
    return {
        f.code for f in ampicillin_content(**changes).validate(ROUNDING_KEYS, setup) if f.blocks
    }


def case(weight: str, daily: str, amount: str, volume: str) -> ReferenceCase:
    return ReferenceCase(
        CaseDirection.DAILY_DOSE_TO_ADMINISTRATION,
        q(weight, "kg"),
        q(daily, "mg/kg/d"),
        q(amount, "mg"),
        stock_label=AMPICILLIN_100.label,
        expected_volume=q(volume, "ml"),
    )


def test_ampicillin_content_is_valid() -> None:
    assert sd_codes() == set()


def test_wrong_amount_fails() -> None:  # AT-32
    cases = (replace(AMPICILLIN_CASE, expected=q("100", "mg")),)
    assert "reference_case_failed" in sd_codes(reference_cases=cases)


def test_wrong_or_missing_volume_fails() -> None:  # AT-32
    wrong = (replace(AMPICILLIN_CASE, expected_volume=q("1.0", "ml")),)
    assert "reference_case_failed" in sd_codes(reference_cases=wrong)
    missing = (replace(AMPICILLIN_CASE, expected_volume=None),)
    assert "reference_case_volume_missing" in sd_codes(reference_cases=missing)


def test_arithmetically_right_but_over_capacity_fails() -> None:  # P-03
    assert "reference_case_failed" in sd_codes(reference_cases=(case("9", "100", "300", "3"),))


def test_excessive_deviation_case_fails() -> None:  # P-03
    assert "reference_case_failed" in sd_codes(reference_cases=(case("0.4", "50", "10", "0.1"),))


def test_case_above_a_hard_dose_limit_fails() -> None:
    assert "reference_case_failed" in sd_codes(reference_cases=(case("1", "500", "170", "1.7"),))


@pytest.mark.parametrize("bound", ["lower", "upper"])
def test_single_dose_reference_obeys_hard_withdrawal_limits(bound: str) -> None:
    content = ampicillin_content()
    limit = Limit(
        LimitTarget.WITHDRAWAL_VOLUME,
        Severity.BLOCK,
        "fictitious withdrawal constraint",
        lower=q("1.2", "ml") if bound == "lower" else None,
        upper=q("1", "ml") if bound == "upper" else None,
    )
    assert "reference_case_failed" in sd_codes(limits=(*content.limits, limit))


def test_single_dose_reference_allows_withdrawal_warning() -> None:
    content = ampicillin_content()
    limit = Limit(LimitTarget.WITHDRAWAL_VOLUME, Severity.WARN, "fictitious", upper=q("1", "ml"))
    assert sd_codes(limits=(*content.limits, limit)) == set()


def test_single_dose_needs_a_valid_maximum_deviation() -> None:
    assert "rounding_deviation_missing" in sd_codes(max_rounding_deviation_pct=None)
    for bad in (Decimal("0"), Decimal("-5"), Decimal("101"), Decimal("NaN"), Decimal("Infinity")):
        assert "rounding_deviation_invalid" in sd_codes(max_rounding_deviation_pct=bad)


def test_rate_cases_are_refused_on_a_single_dose_protocol() -> None:
    assert "reference_case_direction" in sd_codes(reference_cases=(CASE_A,))


def test_reference_weights_in_grams_are_refused_for_single_doses() -> None:  # P-07
    grams = replace(AMPICILLIN_CASE, weight=Quantity.of("3200", "g", Role.WEIGHT))
    assert "weight_unit_not_kg" in sd_codes(reference_cases=(grams,))


def test_without_setup_the_case_fails() -> None:
    assert "reference_case_failed" in sd_codes(setup=None)


def test_case_with_only_the_delivered_dose_over_a_hard_limit_fails() -> None:
    # 395 mg/kg/d is below 400, but 0.5 ml (50 mg) x 3 / 0.35 kg delivers 428.6 mg/kg/d
    assert "reference_case_failed" in sd_codes(reference_cases=(case("0.35", "395", "50", "0.5"),))


def test_warn_level_deviation_case_passes_approval() -> None:
    # 16.67 mg exact -> 0.2 ml = 20 mg, +20 %: above the 15 % maximum (WARN), below twice it
    assert sd_codes(reference_cases=(case("0.5", "100", "20", "0.2"),)) == set()


def test_unknown_stock_label_fails_the_case() -> None:
    unknown = (replace(AMPICILLIN_CASE, stock_label="not approved"),)
    assert "reference_case_failed" in sd_codes(reference_cases=unknown)


def test_empty_stock_list_fails_the_case_without_raising() -> None:
    content = ampicillin_content()
    empty = replace(content.scheme, stock_solutions=())
    for label in (None, AMPICILLIN_100.label):
        result = replace(AMPICILLIN_CASE, stock_label=label).evaluate(
            empty, content.dose_unit, SETUP
        )
        assert not result.passed
        assert result.error is not None


def test_directions_know_their_workflow() -> None:
    assert CaseDirection.DOSE_TO_RATE.workflow is Workflow.INFUSION
    assert CaseDirection.RATE_TO_DOSE.workflow is Workflow.INFUSION
    assert CaseDirection.DAILY_DOSE_TO_ADMINISTRATION.workflow is Workflow.SINGLE_DOSE


def test_a_case_never_runs_against_a_scheme_of_another_workflow() -> None:
    infusion = adrenaline_content()
    single = ampicillin_content()
    assert not AMPICILLIN_CASE.evaluate(infusion.scheme, infusion.dose_unit, SETUP).passed
    assert not CASE_A.evaluate(single.scheme, single.dose_unit, SETUP).passed


def test_evaluate_cases_fails_a_case_with_a_weight_in_grams() -> None:
    grams = replace(AMPICILLIN_CASE, weight=Quantity.of("3200", "g", Role.WEIGHT))
    content = ampicillin_content(reference_cases=(grams,))
    assert [r.passed for r in content.evaluate_cases(SETUP)] == [False]


def test_failed_case_message_carries_the_volume_and_the_reason() -> None:
    wrong = (replace(AMPICILLIN_CASE, expected_volume=q("1.0", "ml")),)
    failed = [
        f
        for f in ampicillin_content(reference_cases=wrong).validate(ROUNDING_KEYS, SETUP)
        if f.code == "reference_case_failed"
    ]
    assert "110 mg / 1 ml" in failed[0].message
    unavailable = [
        f
        for f in ampicillin_content().validate(ROUNDING_KEYS, None)
        if f.code == "reference_case_failed"
    ]
    assert "rounding_unavailable" in unavailable[0].message
