"""The shared single-dose evaluation: one rule for approval and the bedside (P-03, P-04)."""

from __future__ import annotations

from decimal import Decimal
from typing import cast

import pytest
from support import AMPICILLIN_100, SYRINGE_2ML, ampicillin_content, q

from doseframe.findings import Severity
from doseframe.protocols import DeviceProfile, Range, SingleDoseScheme
from doseframe.protocols.single_dose import (
    SingleDoseOutcome,
    SingleDoseSetup,
    evaluate_single_dose,
    rounding_deviation_findings,
)
from doseframe.rounding import NearestStepRounding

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
    assert run("62.5", "9.6").rounded_volume == q("2", "ml")  # exactly the capacity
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
