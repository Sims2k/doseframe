"""The shared single-dose evaluation: one rule for approval and the bedside (P-03, P-04)."""

from __future__ import annotations

from dataclasses import replace
from decimal import Decimal
from typing import cast

import pytest
from support import (
    AMPICILLIN_100,
    CAFFEINE_20,
    SYRINGE_1ML,
    SYRINGE_2ML,
    ampicillin_content,
    caffeine_content,
    q,
)

from doseframe.findings import Severity
from doseframe.protocols import DeviceProfile, Range, SingleDoseScheme
from doseframe.protocols.single_dose import (
    SingleDoseOutcome,
    SingleDoseSetup,
    delivered_daily_dose,
    evaluate_single_dose,
    rounding_deviation_findings,
)
from doseframe.rounding import NearestStepRounding, NoAutoRounding, default_registry
from doseframe.units import Quantity, unit

SETUP_2 = SingleDoseSetup(NearestStepRounding(floor_one_step=False), SYRINGE_2ML)
SCHEME = cast(SingleDoseScheme, ampicillin_content().scheme)


def run(daily: str, weight: str, setup: SingleDoseSetup | None = SETUP_2) -> SingleDoseOutcome:
    return evaluate_single_dose(
        SCHEME, AMPICILLIN_100, q(daily, "mg/kg/d"), q(weight, "kg"), setup, Decimal("15")
    )


def codes(o: SingleDoseOutcome) -> set[tuple[str, Severity]]:
    return {(f.code, f.severity) for f in o.findings}


def test_ampicillin() -> None:  # AT-20
    o = run("100", "3.2")
    assert o.rounded == q("110", "mg")
    assert o.rounded_volume == q("1.1", "ml")
    assert not o.findings


def test_capacity_boundary_passes_and_above_blocks() -> None:  # AT-26
    at_capacity = run("62.5", "9.6")  # exactly the capacity
    assert at_capacity.rounded_volume == q("2", "ml")
    assert not at_capacity.findings
    assert ("above_syringe_capacity", Severity.BLOCK) in codes(run("100", "9"))  # 3 ml


def test_small_negative_deviation_has_no_finding() -> None:  # AT-27
    o = run("122.28", "3.2")  # 130.432 mg exact -> 1.3 ml = 130 mg, -0.33 %
    assert o.deviation_pct is not None
    assert o.deviation_pct < 0
    assert not o.findings


def test_warn_and_block_through_the_evaluation() -> None:  # AT-27
    assert ("rounding_deviation_high", Severity.WARN) in codes(run("100", "0.5"))  # +20 %
    assert ("rounding_deviation_high", Severity.BLOCK) in codes(run("50", "0.4"))  # +50 %


def test_deviation_rule() -> None:  # AT-27 boundaries
    m = Decimal("15")
    assert rounding_deviation_findings(Decimal("15"), m) == []
    assert rounding_deviation_findings(Decimal("-15"), m) == []
    assert [f.severity for f in rounding_deviation_findings(Decimal("30"), m)] == [Severity.WARN]
    assert [f.severity for f in rounding_deviation_findings(Decimal("-20"), m)] == [Severity.WARN]
    assert [f.severity for f in rounding_deviation_findings(Decimal("30.01"), m)] == [
        Severity.BLOCK
    ]


def test_not_drawable() -> None:  # AT-25
    assert ("not_drawable", Severity.BLOCK) in codes(run("0.1", "0.3"))


@pytest.mark.parametrize(
    "device",
    [
        None,
        DeviceProfile("s", "no step", settable_range=Range(None, q("2", "ml"))),
        DeviceProfile("s", "no capacity", step_size=q("0.1", "ml")),
        DeviceProfile(
            "s",
            "step in ml/h",
            step_size=q("0.1", "ml/h"),
            settable_range=Range(None, q("2", "ml")),
        ),
    ],
)
def test_missing_or_wrong_syringe_data_blocks(device: DeviceProfile | None) -> None:  # P-04
    o = run("100", "3.2", SingleDoseSetup(NearestStepRounding(floor_one_step=False), device))
    assert {c for c, s in codes(o) if s is Severity.BLOCK} & {
        "syringe_profile_missing",
        "syringe_profile_incomplete",
    }
    assert o.rounded is None


def test_no_setup_blocks() -> None:
    assert ("rounding_unavailable", Severity.BLOCK) in codes(run("100", "3.2", None))


@pytest.mark.parametrize(
    ("maximum", "code"),
    [
        (None, "rounding_deviation_missing"),
        (Decimal("NaN"), "rounding_deviation_invalid"),
        (Decimal("Infinity"), "rounding_deviation_invalid"),
        (Decimal("0"), "rounding_deviation_invalid"),
        (Decimal("-5"), "rounding_deviation_invalid"),
        (Decimal("101"), "rounding_deviation_invalid"),
    ],
)
def test_evaluation_fails_closed_without_a_valid_maximum(
    maximum: Decimal | None, code: str
) -> None:
    o = evaluate_single_dose(
        SCHEME, AMPICILLIN_100, q("100", "mg/kg/d"), q("3.2", "kg"), SETUP_2, maximum
    )
    assert (code, Severity.BLOCK) in codes(o)
    assert o.rounded is None
    assert o.rounded_volume is None


def test_volume_below_the_syringe_minimum_blocks() -> None:  # P-04
    device = DeviceProfile(
        "s",
        "min 0.5",
        step_size=q("0.1", "ml"),
        settable_range=Range(q("0.5", "ml"), q("2", "ml")),
    )
    setup = SingleDoseSetup(NearestStepRounding(floor_one_step=False), device)
    o = run("100", "0.5", setup)  # 0.2 ml
    assert ("below_syringe_minimum", Severity.BLOCK) in codes(o)
    assert o.rounded is None
    assert run("100", "3.2", setup).rounded == q("110", "mg")


@pytest.mark.parametrize(
    "bounds",
    [Range(q("3", "ml"), q("2", "ml")), Range(q("0.5", "ml/h"), q("2", "ml"))],
)
def test_bad_lower_bound_makes_the_profile_incomplete(bounds: Range) -> None:  # P-04
    device = DeviceProfile("s", "bad min", step_size=q("0.1", "ml"), settable_range=bounds)
    o = run("100", "3.2", SingleDoseSetup(NearestStepRounding(floor_one_step=False), device))
    assert ("syringe_profile_incomplete", Severity.BLOCK) in codes(o)


def test_deviations_of_the_worked_examples() -> None:  # AT-20, AT-21
    ampicillin = run("100", "3.2").deviation_pct
    assert ampicillin is not None
    assert f"{ampicillin:.1f}" == "3.1"
    caffeine = cast(SingleDoseScheme, caffeine_content().scheme)
    o = evaluate_single_dose(
        caffeine,
        CAFFEINE_20,
        q("10", "mg/kg/d"),
        q("0.76", "kg"),
        SingleDoseSetup(NearestStepRounding(floor_one_step=False), SYRINGE_1ML),
        Decimal("15"),
    )
    assert o.rounded == q("4", "mg")
    assert o.deviation_pct is not None
    assert f"{o.deviation_pct:.1f}" == "5.3"


def test_delivered_daily_dose_in_absolute_and_weight_based_units() -> None:
    assert delivered_daily_dose(q("110", "mg"), 3, q("3.2", "kg"), unit("mg/d")) == q("330", "mg/d")
    delivered = delivered_daily_dose(q("110", "mg"), 3, q("3.2", "kg"), unit("mg/kg/d"))
    assert f"{delivered.value:.3f}" == "103.125"


def test_choice_warns_for_both_sides_of_the_exact_dose() -> None:
    outcome = run(
        "100", "0.75", SingleDoseSetup(default_registry().get("choose_step"), SYRINGE_2ML)
    )
    assert outcome.offers_choice
    assert [option.amount for option in outcome.options] == [q("20", "mg"), q("30", "mg")]
    assert [option.deviation_pct for option in outcome.options] == [Decimal("-20"), Decimal("20")]
    assert all(option.is_usable() for option in outcome.options)
    assert all(
        [f.severity for f in option.findings] == [Severity.WARN] for option in outcome.options
    )


def test_choice_preserves_both_reasons_when_neither_option_can_be_drawn() -> None:
    outcome = run("30", "0.4", SingleDoseSetup(default_registry().get("choose_step"), SYRINGE_2ML))
    assert [option.volume for option in outcome.options] == [q("0", "ml"), q("0.1", "ml")]
    assert [option.is_usable() for option in outcome.options] == [False, False]
    assert [option.findings[0].code for option in outcome.options] == [
        "not_drawable",
        "rounding_deviation_high",
    ]


def test_choice_keeps_a_drawable_option_beside_a_zero_volume() -> None:
    outcome = run("95", "0.3", SingleDoseSetup(default_registry().get("choose_step"), SYRINGE_2ML))
    assert outcome.exact_volume == q("0.095", "ml")
    assert [option.volume for option in outcome.options] == [q("0", "ml"), q("0.1", "ml")]
    assert [option.is_usable() for option in outcome.options] == [False, True]
    assert outcome.options[0].findings[0].code == "not_drawable"
    assert outcome.findings == ()


def test_choice_reference_requires_the_amount_named_at_the_draw_volume() -> None:
    stock = replace(AMPICILLIN_100, strength=q("46", "mg/ml"))
    scheme = replace(SCHEME, stock_solutions=(stock,))
    content = ampicillin_content()
    case = replace(
        content.reference_cases[0],
        weight=q("0.3", "kg"),
        input=q("46", "mg/kg/d"),
        expected=q("5", "mg"),
        expected_volume=q("0.1", "ml"),
    )
    setup = SingleDoseSetup(default_registry().get("choose_step"), SYRINGE_2ML)
    assert not case.evaluate(scheme, content.dose_unit, setup, (), Decimal("15")).passed
    exact = replace(case, expected=q("4.6", "mg"))
    assert exact.evaluate(scheme, content.dose_unit, setup, (), Decimal("15")).passed


class LegacyFixedStep(NoAutoRounding):
    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity:
        return q("0.3", "ml")


def test_legacy_custom_round_override_is_preserved() -> None:
    outcome = run("100", "0.75", SingleDoseSetup(LegacyFixedStep(), SYRINGE_2ML))
    assert not outcome.offers_choice
    assert outcome.rounded == q("30", "mg")
