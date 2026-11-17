"""An alternative instance changes plug-ins without removing the mandatory prefix."""

from __future__ import annotations

from dataclasses import replace

from doseframe import CheckContext, DeviceProfile, Finding, Quantity, Severity
from examples.second_clinic import CeilingToDeviceStep, build_clinic_b, demo_context, run_demo


def test_clinic_b_selects_its_rule_without_changing_framework_defaults() -> None:
    registry, _ = build_clinic_b()
    context = demo_context()
    assert context.rate is not None
    assert registry.get("none").round(context.rate, context.device) is None
    assert registry.get("clinic_b_ceil_to_step").round(context.rate, context.device) == Quantity.of(
        "0.10", "ml/h"
    )
    assert {"none", "nearest_pump_step", "nearest_step"} < registry.keys()


def test_clinic_b_adds_its_check_after_the_invariant_prefix() -> None:
    _, chain = build_clinic_b()
    assert [type(check).__name__ for check in chain.checks] == [
        "UnitCheck",
        "LimitCheck",
        "TrainingOnlyCheck",
    ]
    findings = chain.run(demo_context())
    assert [finding.code for finding in findings] == ["clinic_b_training_only"]


def test_clinic_b_cannot_turn_a_core_block_into_a_success() -> None:
    class CountingCheck:
        calls = 0

        def check(self, ctx: CheckContext) -> list[Finding]:
            self.calls += 1
            return [Finding("should_not_run", Severity.INFO, "test")]

    _, chain = build_clinic_b()
    counter = CountingCheck()
    chain.append(counter)
    invalid = replace(demo_context(), weight=Quantity.of("20", "kg"))
    findings = chain.run(invalid)
    assert any(finding.blocks for finding in findings)
    assert counter.calls == 0
    assert "clinic_b_training_only" not in [finding.code for finding in findings]


def test_demo_reports_actual_extension_effects() -> None:
    result = run_demo()
    assert result["exact_rate"] == "0.096 ml/h"
    assert result["clinic_b_rate"] == "0.1 ml/h"
    assert result["clinic_a_rate"] is None
    assert result["check_codes"] == ["clinic_b_training_only"]


def test_custom_rounding_respects_equivalent_rate_units() -> None:
    device = DeviceProfile("training", "Training", step_size=Quantity.of("0.05", "ml/h"))
    assert CeilingToDeviceStep().round(Quantity.of("0.002", "ml/min"), device) == Quantity.of(
        "0.0025", "ml/min"
    )


def test_custom_rounding_requires_a_configured_step() -> None:
    value = Quantity.of("0.096", "ml/h")
    assert CeilingToDeviceStep().round(value, None) is None
    assert CeilingToDeviceStep().round(value, DeviceProfile("training", "Training")) is None
