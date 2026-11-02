"""Two fictitious instance configurations using the same medication framework.

Engineering demonstration only. Values and rounding choices are not clinical rules.
Run from the repository root: PYTHONPATH=packages/doseframe/src python3 examples/second_clinic.py
"""

from __future__ import annotations

import json
from datetime import date
from decimal import ROUND_CEILING

from doseframe import (
    CheckChain,
    CheckContext,
    CheckMode,
    DeviceProfile,
    Finding,
    Quantity,
    RoundingPolicyRegistry,
    Severity,
    WeightScope,
    default_registry,
    parse_unit,
)


class CeilingToDeviceStep:
    """Fictitious alternative policy: round upward to the configured step."""

    def round(self, value: Quantity, device: DeviceProfile | None) -> Quantity | None:
        if device is None or device.step_size is None:
            return None
        step = device.step_size
        count = (value / step).value.to_integral_value(rounding=ROUND_CEILING)
        return Quantity(count * step.value, step.unit).to(value.unit)


class TrainingOnlyCheck:
    """Adds an instance-specific explanation after the mandatory checks."""

    def check(self, ctx: CheckContext) -> list[Finding]:
        return [
            Finding("clinic_b_training_only", Severity.INFO, "Fictitious clinic B training rule")
        ]


def build_clinic_b() -> tuple[RoundingPolicyRegistry, CheckChain]:
    registry = default_registry()
    registry.register("clinic_b_ceil_to_step", CeilingToDeviceStep())
    chain = CheckChain()
    chain.append(TrainingOnlyCheck())
    return registry, chain


def demo_context() -> CheckContext:
    return CheckContext(
        mode=CheckMode.CALCULATION,
        today=date(2026, 11, 3),
        expected_dose_unit=parse_unit("µg/kg/min"),
        weight_scope=WeightScope(Quantity.of("0.3", "kg"), Quantity.of("10", "kg")),
        weight=Quantity.of("2.4", "kg"),
        dose=Quantity.of("0.02", "µg/kg/min"),
        rate=Quantity.of("0.096", "ml/h"),
        device=DeviceProfile(
            "training", "Fictitious training device", step_size=Quantity.of("0.01", "ml/h")
        ),
    )


def run_demo() -> dict[str, object]:
    context = demo_context()
    assert context.rate is not None
    clinic_a = default_registry()
    registry, chain = build_clinic_b()
    original = clinic_a.get("none").round(context.rate, context.device)
    alternative = registry.get("clinic_b_ceil_to_step").round(context.rate, context.device)
    return {
        "notice": "Fictitious engineering example; not a clinical configuration",
        "exact_rate": str(context.rate),
        "clinic_a_rate": str(original) if original is not None else None,
        "clinic_b_rate": str(alternative) if alternative is not None else None,
        "check_order": [type(check).__name__ for check in chain.checks],
        "check_codes": [finding.code for finding in chain.run(context)],
    }


if __name__ == "__main__":
    print(json.dumps(run_demo(), indent=2, ensure_ascii=False))
