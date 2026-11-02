"""The check chain (hot-spot 4) and the mandatory checks (spec Section 6)."""

from __future__ import annotations

from dataclasses import replace
from datetime import date

import pytest
from support import q

from doseframe.checks import (
    Check,
    CheckChain,
    CheckContext,
    CheckMode,
    Finding,
    LimitCheck,
    Severity,
    UnitCheck,
    blocking,
)
from doseframe.protocols.device import DeviceProfile, Range
from doseframe.protocols.limits import Limit, LimitTarget, WeightScope
from doseframe.units.catalog import unit

TODAY = date(2026, 10, 6)
PUMP = DeviceProfile(
    "pump",
    "Demo pump",
    step_size=q("0.01", "ml/h"),
    settable_range=Range(q("0.01", "ml/h"), q("999.99", "ml/h")),
    approved_range=Range(q("0.01", "ml/h"), q("200", "ml/h")),
    low_rate_warning_below=q("0.1", "ml/h"),
)
HARD = Limit(LimitTarget.DOSE, Severity.BLOCK, "fictitious", upper=q("2", "µg/kg/min"))
SOFT = Limit(LimitTarget.DOSE, Severity.WARN, "fictitious", upper=q("1", "µg/kg/min"))


@pytest.fixture
def ctx() -> CheckContext:
    """Example A with a setting of 0.10 ml/h."""
    return CheckContext(
        mode=CheckMode.CALCULATION,
        today=TODAY,
        expected_dose_unit=unit("µg/kg/min"),
        weight_scope=WeightScope(q("0.3", "kg"), q("10", "kg")),
        weight=q("2.4", "kg"),
        dose=q("0.02", "µg/kg/min"),
        rate=q("0.096", "ml/h"),
        setting=q("0.10", "ml/h"),
        delivered_dose=q("0.020833", "µg/kg/min"),
        withdrawal_volume=q("1.5", "ml"),
        limits=(SOFT, HARD),
        device=PUMP,
        review_due=date(2027, 1, 1),
    )


def codes(findings: list[Finding]) -> list[str]:
    return [f.code for f in findings]


def test_example_a_only_warns_about_the_low_rate(ctx: CheckContext) -> None:
    findings = CheckChain().run(ctx)
    assert codes(findings) == ["rate_below_low_rate_threshold"]
    assert findings[0].severity is Severity.WARN
    assert findings[0].params["threshold"] == "0.1 ml/h"
    assert not blocking(findings)


def test_ten_kg_belongs_to_the_next_protocol(ctx: CheckContext) -> None:
    findings = CheckChain().run(replace(ctx, weight=q("10.0", "kg")))
    assert codes(findings)[0] == "weight_out_of_scope"
    assert blocking(findings)


class TestUnitCheck:
    def test_per_hour_dose_for_a_per_minute_protocol_blocks(self, ctx: CheckContext) -> None:
        findings = CheckChain().run(replace(ctx, dose=q("1.2", "µg/kg/h")))
        assert codes(findings) == ["dose_unit_mismatch"]
        assert findings[0].params == {"entered": "µg/kg/h", "expected": "µg/kg/min"}

    def test_equal_amount_in_other_unit_still_blocks(self, ctx: CheckContext) -> None:
        """No silent conversion, even when the value would be the same physical dose."""
        findings = UnitCheck().check(replace(ctx, dose=q("20", "ng/kg/min")))
        assert codes(findings) == ["dose_unit_mismatch"]

    def test_unit_problems_from_the_calculation(self, ctx: CheckContext) -> None:
        problem = Finding("incompatible_unit", Severity.BLOCK, "IU against mg/ml")
        findings = CheckChain().run(replace(ctx, problems=(problem, problem)))
        assert findings == [problem]

    def test_chain_stops_after_unit_block(self, ctx: CheckContext) -> None:
        findings = CheckChain().run(replace(ctx, dose=q("1", "µg/kg/h"), weight=q("50", "kg")))
        assert "weight_out_of_scope" not in codes(findings)


class TestLimitCheck:
    def test_hard_limit_blocks(self, ctx: CheckContext) -> None:
        """The wireframe case: 20 µg/kg/min, probably a per-hour value."""
        findings = LimitCheck().check(replace(ctx, dose=q("20", "µg/kg/min"), delivered_dose=None))
        assert codes(findings) == [
            "dose_above_limit",
            "dose_above_limit",
            "rate_below_low_rate_threshold",
        ]
        assert [f.severity for f in findings[:2]] == [Severity.WARN, Severity.BLOCK]
        assert findings[1].params["justification"] == "fictitious"

    def test_lower_limit(self, ctx: CheckContext) -> None:
        low = Limit(LimitTarget.RATE, Severity.WARN, "too slow", lower=q("0.5", "ml/h"))
        findings = LimitCheck().check(replace(ctx, limits=(low,)))
        assert "rate_below_limit" in codes(findings)

    def test_setting_and_withdrawal_limits(self, ctx: CheckContext) -> None:
        limits = (
            Limit(LimitTarget.SETTING, Severity.WARN, "x", upper=q("0.05", "ml/h")),
            Limit(LimitTarget.WITHDRAWAL_VOLUME, Severity.BLOCK, "min draw", lower=q("2", "ml")),
        )
        findings = LimitCheck().check(replace(ctx, limits=limits))
        assert {"setting_above_limit", "withdrawal_volume_below_limit"} <= set(codes(findings))

    def test_limit_in_an_incompatible_unit(self, ctx: CheckContext) -> None:
        wrong = Limit(LimitTarget.DOSE, Severity.WARN, "x", upper=q("1", "IU/kg/h"))
        findings = LimitCheck().check(replace(ctx, limits=(wrong,), delivered_dose=None))
        assert codes(findings)[0] == "limit_unit_mismatch"

    def test_reverse_check_keeps_the_numbers(self, ctx: CheckContext) -> None:
        """Spec S-1: a running pump above the hard limit warns instead of hiding the dose."""
        running = replace(
            ctx,
            mode=CheckMode.REVERSE_CHECK,
            dose=None,
            delivered_dose=q("3", "µg/kg/min"),
            setting=None,
        )
        findings = CheckChain().run(running)
        assert "delivered_dose_above_limit" in codes(findings)
        assert not blocking(findings)

    def test_reverse_check_withdrawal_limit_still_blocks(self, ctx: CheckContext) -> None:
        limit = Limit(LimitTarget.WITHDRAWAL_VOLUME, Severity.BLOCK, "x", lower=q("2", "ml"))
        running = replace(ctx, mode=CheckMode.REVERSE_CHECK, limits=(limit,))
        assert blocking(LimitCheck().check(running))

    def test_structural_problems_block(self, ctx: CheckContext) -> None:
        overdraw = Finding("overdraw", Severity.BLOCK, "60 ml in 50 ml")
        assert codes(LimitCheck().check(replace(ctx, problems=(overdraw,))))[0] == "overdraw"

    def test_review_overdue_warns(self, ctx: CheckContext) -> None:
        findings = LimitCheck().check(replace(ctx, review_due=date(2026, 10, 5)))
        overdue = [f for f in findings if f.code == "review_overdue"]
        assert overdue[0].severity is Severity.WARN
        assert overdue[0].params == {"review_due": "2026-10-05"}

    def test_review_due_today_is_not_overdue(self, ctx: CheckContext) -> None:
        assert "review_overdue" not in codes(LimitCheck().check(replace(ctx, review_due=TODAY)))


class TestDevice:
    def test_unknown_device_is_said_so(self, ctx: CheckContext) -> None:
        findings = LimitCheck().check(replace(ctx, device=None))
        assert codes(findings) == ["device_not_on_file"]
        assert findings[0].severity is Severity.INFO

    def test_setting_between_steps_blocks(self, ctx: CheckContext) -> None:
        findings = LimitCheck().check(replace(ctx, setting=q("0.095", "ml/h")))
        assert "setting_not_a_step" in codes(findings)

    def test_setting_outside_pump_range_blocks(self, ctx: CheckContext) -> None:
        findings = LimitCheck().check(replace(ctx, setting=q("1200", "ml/h"), rate=q("1", "ml/h")))
        assert {"setting_not_settable", "setting_outside_approved_range"} <= set(codes(findings))

    def test_device_with_unknown_properties(self, ctx: CheckContext) -> None:
        bare = DeviceProfile("x", "Unknown pump")
        assert LimitCheck().check(replace(ctx, device=bare)) == []


class WardCheck:
    """A hospital's own check, appended in its container."""

    def __init__(self) -> None:
        self.calls = 0

    def check(self, ctx: CheckContext) -> list[Finding]:
        self.calls += 1
        if ctx.weight > q("5", "kg"):
            return [Finding("ward_weight", Severity.WARN, "ward rule")]
        return []


class TestHotSpot:
    def test_appended_check_runs_after_the_mandatory_ones(self, ctx: CheckContext) -> None:
        ward = WardCheck()
        chain = CheckChain()
        chain.append(ward)
        assert isinstance(ward, Check)
        assert [type(c).__name__ for c in chain.checks] == ["UnitCheck", "LimitCheck", "WardCheck"]
        findings = chain.run(replace(ctx, weight=q("6", "kg")))
        assert codes(findings) == ["rate_below_low_rate_threshold", "ward_weight"]

    def test_appended_check_does_not_run_after_a_block(self, ctx: CheckContext) -> None:
        ward = WardCheck()
        chain = CheckChain()
        chain.append(ward)
        chain.run(replace(ctx, weight=q("12", "kg")))
        assert ward.calls == 0

    @pytest.mark.parametrize("replacement", [None, (), (WardCheck(),)])
    def test_constructor_cannot_replace_mandatory_checks(self, replacement: object) -> None:
        with pytest.raises(TypeError, match="mandatory"):
            CheckChain(mandatory=replacement)  # ty: ignore[unknown-argument]

    def test_mandatory_checks_cannot_be_removed_through_the_api(self) -> None:
        chain = CheckChain()
        assert not hasattr(chain, "remove")
        assert not hasattr(chain, "insert")
        assert isinstance(chain.checks, tuple)
