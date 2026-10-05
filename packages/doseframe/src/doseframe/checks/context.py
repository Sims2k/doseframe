"""What a check sees: the inputs, the computed values, and the approved protocol data."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from enum import StrEnum

from doseframe.findings import Finding
from doseframe.protocols.device import DeviceProfile
from doseframe.protocols.limits import Limit, WeightScope
from doseframe.units import Quantity, Unit


class CheckMode(StrEnum):
    CALCULATION = "calculation"  # a new perfusor: dose to rate
    REVERSE_CHECK = "reverse_check"  # a running perfusor: rate to dose


@dataclass(frozen=True, slots=True)
class CheckContext:
    """Everything the checks need, with no reference to how it was computed.

    `problems` are findings the calculation itself produced, for example a structural rule or a
    unit that does not fit. Computed values are None where the computation was impossible.
    In a calculation, `rate` is the exact rate and `dose` the prescribed dose. In a reverse check,
    `rate` is the rate read off the pump and `delivered_dose` what it delivers.
    """

    mode: CheckMode
    today: date
    expected_dose_unit: Unit
    weight_scope: WeightScope
    weight: Quantity
    dose: Quantity | None = None
    rate: Quantity | None = None
    setting: Quantity | None = None
    delivered_dose: Quantity | None = None
    withdrawal_volume: Quantity | None = None
    limits: tuple[Limit, ...] = ()
    device: DeviceProfile | None = None
    review_due: date | None = None
    problems: tuple[Finding, ...] = ()
