"""Hot-spot 4: the check chain (Chain of Responsibility) and the mandatory checks.

The chain holds its checks as a list instead of next-links, so the mandatory checks come first
and cannot be removed or reordered. A hospital can only append its own checks.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import Protocol, runtime_checkable

from doseframe.checks.context import CheckContext, CheckMode
from doseframe.findings import Finding, Severity
from doseframe.protocols.device import Range
from doseframe.protocols.limits import Limit, LimitTarget
from doseframe.units import IncompatibleUnitError, Quantity

# Codes of calculation problems that are about units; UnitCheck reports them.
UNIT_PROBLEM_CODES = frozenset({"unit_role", "incompatible_unit", "dose_unit_mismatch"})


@runtime_checkable
class Check(Protocol):
    def check(self, ctx: CheckContext) -> list[Finding]: ...


class UnitCheck:
    """Units must be exactly the ones the protocol expects; nothing is converted silently.

    A dose entered in µg/kg/h for a protocol in µg/kg/min is blocked, not converted: that factor
    of 60 is the error the hospital fears most (UX-04).
    """

    def check(self, ctx: CheckContext) -> list[Finding]:
        findings = [p for p in ctx.problems if p.code in UNIT_PROBLEM_CODES]
        if ctx.dose is not None and ctx.dose.unit != ctx.expected_dose_unit:
            findings.append(
                Finding(
                    "dose_unit_mismatch",
                    Severity.BLOCK,
                    f"dose entered in {ctx.dose.unit.symbol}, protocol expects "
                    f"{ctx.expected_dose_unit.symbol}",
                    {"entered": ctx.dose.unit.symbol, "expected": ctx.expected_dose_unit.symbol},
                )
            )
        return _unique(findings)


class LimitCheck:
    """Structural rules, the weight range, approved limits, the device profile, the review date."""

    def check(self, ctx: CheckContext) -> list[Finding]:
        findings = [p for p in ctx.problems if p.code not in UNIT_PROBLEM_CODES]
        if not ctx.weight_scope.contains(ctx.weight):
            findings.append(
                Finding(
                    "weight_out_of_scope",
                    Severity.BLOCK,
                    f"{ctx.weight} is outside {ctx.weight_scope.describe()}",
                    {"weight": str(ctx.weight), "scope": ctx.weight_scope.describe()},
                )
            )
        for limit in ctx.limits:
            findings += _limit_findings(limit, ctx)
        findings += _device_findings(ctx)
        if ctx.review_due is not None and ctx.review_due < ctx.today:
            findings.append(
                Finding(
                    "review_overdue",
                    Severity.WARN,
                    f"review date {ctx.review_due.isoformat()} has passed",
                    {"review_due": ctx.review_due.isoformat()},
                )
            )
        return findings


class CheckChain:
    """Runs the mandatory checks, then the appended ones; stops after the first BLOCK."""

    def __init__(self, mandatory: Sequence[Check] | None = None) -> None:
        self._checks: list[Check] = list(mandatory or (UnitCheck(), LimitCheck()))

    def append(self, check: Check) -> None:
        self._checks.append(check)

    @property
    def checks(self) -> tuple[Check, ...]:
        return tuple(self._checks)

    def run(self, ctx: CheckContext) -> list[Finding]:
        findings: list[Finding] = []
        for check in self._checks:
            found = check.check(ctx)
            findings += found
            if any(f.blocks for f in found):
                break
        return findings


# --- limits and device ----------------------------------------------------------------------


def _targets(limit: Limit, ctx: CheckContext) -> list[tuple[str, Quantity]]:
    match limit.target:
        case LimitTarget.DOSE:
            values = [("dose", ctx.dose), ("delivered_dose", ctx.delivered_dose)]
        case LimitTarget.RATE:
            values = [("rate", ctx.rate)]
        case LimitTarget.SETTING:
            values = [("setting", ctx.setting)]
        case LimitTarget.WITHDRAWAL_VOLUME:
            values = [("withdrawal_volume", ctx.withdrawal_volume)]
    return [(name, value) for name, value in values if value is not None]


def _limit_findings(limit: Limit, ctx: CheckContext) -> list[Finding]:
    severity = limit.severity
    # In a reverse check the pump is already running: hiding what it delivers would hide the most
    # important fact, so dose and rate limits warn and the numbers stay visible (spec S-1).
    if ctx.mode is CheckMode.REVERSE_CHECK and limit.target in {LimitTarget.DOSE, LimitTarget.RATE}:
        severity = min(severity, Severity.WARN)
    findings: list[Finding] = []
    for name, value in _targets(limit, ctx):
        try:
            bound = limit.violated_by(value)
        except IncompatibleUnitError:
            findings.append(
                Finding(
                    "limit_unit_mismatch",
                    Severity.BLOCK,
                    f"limit on {limit.target} does not fit {value.unit.symbol}",
                    {"target": limit.target.value, "unit": value.unit.symbol},
                )
            )
            continue
        if bound is None:
            continue
        side = "above" if limit.upper is not None and bound is limit.upper else "below"
        findings.append(
            Finding(
                f"{name}_{side}_limit",
                severity,
                f"{name} {value} is {side} the limit {bound}",
                {"value": str(value), "limit": str(bound), "justification": limit.justification},
            )
        )
    return findings


def _device_findings(ctx: CheckContext) -> list[Finding]:
    device = ctx.device
    if device is None:
        return [Finding("device_not_on_file", Severity.INFO, "pump suitability not checked")]
    findings: list[Finding] = []
    if ctx.setting is not None:
        findings += _setting_findings(ctx.setting, device.settable_range, device.step_size)
    for name, value in (("rate", ctx.rate), ("setting", ctx.setting)):
        if value is None:
            continue
        if device.approved_range is not None and not device.approved_range.contains(value):
            findings.append(
                Finding(
                    f"{name}_outside_approved_range",
                    Severity.WARN,
                    f"{name} {value} is outside the approved range of {device.name}",
                    {"value": str(value), "device": device.name},
                )
            )
        threshold = device.low_rate_warning_below
        if threshold is not None and value < threshold:
            findings.append(
                Finding(
                    f"{name}_below_low_rate_threshold",
                    Severity.WARN,
                    f"{name} {value} is below {threshold}",
                    {"value": str(value), "threshold": str(threshold), "device": device.name},
                )
            )
    return findings


def _setting_findings(
    setting: Quantity, settable: Range | None, step: Quantity | None
) -> list[Finding]:
    findings: list[Finding] = []
    if settable is not None and not settable.contains(setting):
        findings.append(
            Finding(
                "setting_not_settable",
                Severity.BLOCK,
                f"the pump cannot be set to {setting}",
                {"value": str(setting)},
            )
        )
    if step is not None and (setting.to(step.unit).value % step.value) != 0:
        findings.append(
            Finding(
                "setting_not_a_step",
                Severity.BLOCK,
                f"{setting} is not a multiple of the pump step {step}",
                {"value": str(setting), "step": str(step)},
            )
        )
    return findings


def _unique(findings: list[Finding]) -> list[Finding]:
    seen: set[tuple[str, str]] = set()
    result: list[Finding] = []
    for finding in findings:
        key = (finding.code, finding.message)
        if key not in seen:
            seen.add(key)
            result.append(finding)
    return result
