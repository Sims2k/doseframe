"""What the clinical use cases return. Plain values: the adapters decide how to show them."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from doseframe.calculation import Derivation, InfusedEstimate
from doseframe.findings import Finding, blocking
from doseframe.protocols import (
    DosePreparation,
    Preparation,
    ProtocolTitle,
    Range,
    StockSolution,
    WeightScope,
    Workflow,
)
from doseframe.protocols.single_dose import DoseOption
from doseframe.units import Quantity, Unit


@dataclass(frozen=True, slots=True)
class VersionRef:
    """The protocol version a result is based on, as shown in the context bar."""

    version_id: str
    protocol_id: str
    protocol_name: str
    """The standard name (V3-12): `title.text()` with the stored weight bounds."""
    medication_name: str
    number: int
    scheme_kind: str
    workflow: Workflow
    dose_unit: Unit
    usual_dose_units: tuple[Unit, ...]
    weight_scope: WeightScope
    stock_solutions: tuple[StockSolution, ...]
    notes: tuple[str, ...]
    fictitious: bool
    review_overdue: bool
    device_name: str | None = None
    title: ProtocolTitle | None = None


@dataclass(frozen=True, slots=True)
class ProtocolMatch:
    """A published version whose weight range contains the weight; the user confirms one."""

    version: VersionRef
    concentration: Quantity | None
    reference_dose: Quantity | None


@dataclass(frozen=True, slots=True)
class SettingStep:
    setting: Quantity
    delivered_dose: Quantity | None
    deviation_pct: Decimal | None
    findings: tuple[Finding, ...]


@dataclass(frozen=True, slots=True)
class CalculationResult:
    """A new perfusor: preparation, exact rate, and the effect of a pump setting."""

    version: VersionRef
    weight: Quantity
    dose: Quantity
    dose_entered: Quantity
    stock: StockSolution | None
    preparation: Preparation | None
    concentration: Derivation | None
    exact_rate: Derivation | None
    suggested_setting: Quantity | None
    suggested_dose: Quantity | None
    suggested_deviation_pct: Decimal | None
    setting: Quantity | None
    dose_at_setting: Derivation | None
    deviation_pct: Decimal | None
    usual_range: Range | None
    dose_views: tuple[Quantity, ...]
    findings: tuple[Finding, ...]

    setting_steps: tuple[SettingStep, ...] = ()

    def is_usable(self) -> bool:
        """False when any finding blocks; then no number may be shown."""
        return not blocking(self.findings) and self.exact_rate is not None


@dataclass(frozen=True, slots=True)
class SingleDoseResult:
    """A divided daily dose: the exact amount, the amount that can be drawn up, the deviation."""

    version: VersionRef
    weight: Quantity
    daily_dose_entered: Quantity
    daily_dose: Quantity
    stock: StockSolution | None
    exact: Derivation | None
    exact_volume: Quantity | None
    options: tuple[DoseOption, ...]
    offers_choice: bool
    doses_per_day: int
    usual_range: Range | None
    findings: tuple[Finding, ...]

    fallback_note: str | None = None

    @property
    def legacy_option(self) -> DoseOption | None:
        return self.options[0] if self.options and not self.offers_choice else None

    @property
    def rounded(self) -> Quantity | None:
        return self.legacy_option.amount if self.legacy_option else None

    @property
    def rounded_volume(self) -> Quantity | None:
        return self.legacy_option.volume if self.legacy_option else None

    @property
    def deviation_pct(self) -> Decimal | None:
        return self.legacy_option.deviation_pct if self.legacy_option else None

    @property
    def preparation(self) -> DosePreparation | None:
        return self.legacy_option.preparation if self.legacy_option else None

    def is_usable(self) -> bool:
        return not blocking(self.findings) and any(option.is_usable() for option in self.options)


class ConcentrationSource(StrEnum):
    LABEL = "label"
    PROTOCOL = "protocol"


@dataclass(frozen=True, slots=True)
class ReverseCheckResult:
    """A running perfusor: the dose it delivers at the rate read off the pump."""

    version: VersionRef
    weight: Quantity
    rate: Quantity
    concentration: Quantity | None
    concentration_source: ConcentrationSource
    protocol_concentration: Quantity | None
    implied_preparation_weight: Quantity | None
    delivered_dose: Derivation | None
    prescribed_dose: Quantity | None
    deviation_pct: Decimal | None
    findings: tuple[Finding, ...]
    dose_views: tuple[Quantity, ...] = ()
    usual_range: Range | None = None
    infused: InfusedEstimate | None = None

    rate_difference: Quantity | None = None

    def is_usable(self) -> bool:
        return not blocking(self.findings) and self.delivered_dose is not None


class UnusableReason(StrEnum):
    WITHDRAWN = "withdrawn"
    SUPERSEDED = "superseded"
    NOT_PUBLISHED = "not_published"
    NOT_FOUND = "not_found"
    STORAGE_UNAVAILABLE = "storage_unavailable"
    WRONG_WORKFLOW = "wrong_workflow"


@dataclass(frozen=True, slots=True)
class Unavailable:
    """No numbers at all: why, since when, and what to do instead (BE-06, AT-08)."""

    reason: UnusableReason
    fallback_note: str
    since: datetime | None = None
