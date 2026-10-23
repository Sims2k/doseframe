"""Device profiles and ranges: what is known about a pump and syringe combination."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from doseframe.units import Quantity


@dataclass(frozen=True, slots=True)
class Range:
    """A closed range, lower ≤ value ≤ upper. Either bound may be open (None)."""

    lower: Quantity | None = None
    upper: Quantity | None = None

    def contains(self, value: Quantity) -> bool:
        if self.lower is not None and value < self.lower:
            return False
        return not (self.upper is not None and value > self.upper)


@dataclass(frozen=True, slots=True)
class DeviceProfile:
    """What is documented about a pump. Unknown properties are None: "not on file", never "fine".

    `step_size` is the setting resolution, `settable_range` what the pump accepts at all,
    `approved_range` the range the hospital approved for clinical use, and
    `low_rate_warning_below` the rate under which a warning is shown (0.1 ml/h in this hospital).
    """

    id: str
    name: str
    step_size: Quantity | None = None
    settable_range: Range | None = None
    approved_range: Range | None = None
    low_rate_warning_below: Quantity | None = None


@dataclass(frozen=True, slots=True)
class DeviceProfileChange:
    """One saved state of an unused profile: who saved it and when.

    The office makes a profile immutable once a protocol approval references it. New settings
    require a new profile ID and protocol approval; the history records edits before first use.
    """

    profile: DeviceProfile
    at: datetime
    actor: str
