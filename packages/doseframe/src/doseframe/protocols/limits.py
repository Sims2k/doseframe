"""Weight ranges and limits: approved protocol data, never developer decisions (PR-02)."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass
from enum import StrEnum

from doseframe.findings import Severity
from doseframe.protocols.device import Range
from doseframe.units import Quantity


@dataclass(frozen=True, slots=True)
class WeightScope:
    """A half-open weight range: lower ≤ weight < upper.

    The lower limit is included and the upper limit excluded, so a child of exactly 10.0 kg uses
    the protocol "from 10 kg" (confirmed by the senior physician). Either bound may be open.
    """

    lower: Quantity | None = None
    upper: Quantity | None = None

    def contains(self, weight: Quantity) -> bool:
        if self.lower is not None and weight < self.lower:
            return False
        return not (self.upper is not None and weight >= self.upper)

    def describe(self) -> str:
        low = str(self.lower) if self.lower is not None else "0 kg"
        high = str(self.upper) if self.upper is not None else "∞"
        return f"[{low}, {high})"


class LimitTarget(StrEnum):
    DOSE = "dose"
    RATE = "rate"
    WITHDRAWAL_VOLUME = "withdrawal_volume"
    SETTING = "setting"


@dataclass(frozen=True, slots=True)
class Limit:
    """A warning or hard limit on one value, with its written justification.

    A value below `lower` or above `upper` gives a finding with this limit's severity.
    """

    target: LimitTarget
    severity: Severity
    justification: str
    lower: Quantity | None = None
    upper: Quantity | None = None

    def violated_by(self, value: Quantity) -> Quantity | None:
        """The bound the value crosses, or None."""
        if self.lower is not None and value < self.lower:
            return self.lower
        if self.upper is not None and value > self.upper:
            return self.upper
        return None


def usual_range(limits: Iterable[Limit]) -> Range | None:
    """The usual dose range: the bounds of the one WARN dose limit, if exactly one exists."""
    warn = [
        limit
        for limit in limits
        if limit.target is LimitTarget.DOSE and limit.severity is Severity.WARN
    ]
    if len(warn) != 1:
        return None
    return Range(warn[0].lower, warn[0].upper)
