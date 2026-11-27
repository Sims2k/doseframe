"""Protocols: governed protocol versions and their content.

`ProtocolVersion` is the aggregate root: its preparation scheme (hot-spot 3), weight range,
limits, reference cases and lifecycle state change only through its operations.
"""

from __future__ import annotations

from doseframe.protocols.activation import activate_due
from doseframe.protocols.device import DeviceProfile, DeviceProfileChange, Range
from doseframe.protocols.diff import FieldChange, diff_contents, flatten
from doseframe.protocols.errors import (
    GovernanceError,
    GuardFailedError,
    IllegalTransitionError,
    PermissionDeniedError,
)
from doseframe.protocols.limits import Limit, LimitTarget, WeightScope, usual_range
from doseframe.protocols.model import Actor, Medication, Protocol, UserRole
from doseframe.protocols.naming import ProtocolTitle, describe_weight, title_of
from doseframe.protocols.reference import CaseDirection, CaseResult, ReferenceCase
from doseframe.protocols.schemes import (
    DosePreparation,
    IndividualPreparationScheme,
    InfusionScheme,
    Preparation,
    PreparationScheme,
    PreparationStep,
    SchemeRegistry,
    SingleDoseScheme,
    StandardConcentrationScheme,
    StepKind,
    StockSolution,
    TwoStepPreparationScheme,
    Workflow,
    default_schemes,
)
from doseframe.protocols.single_dose import (
    SingleDoseOutcome,
    SingleDoseSetup,
    evaluate_single_dose,
)
from doseframe.protocols.version import (
    EventKind,
    LifecycleEvent,
    LifecycleState,
    Operation,
    ProtocolVersion,
    StateName,
    VersionContent,
)

__all__ = [
    "Actor",
    "CaseDirection",
    "CaseResult",
    "DeviceProfile",
    "DeviceProfileChange",
    "DosePreparation",
    "EventKind",
    "FieldChange",
    "GovernanceError",
    "GuardFailedError",
    "IllegalTransitionError",
    "IndividualPreparationScheme",
    "InfusionScheme",
    "LifecycleEvent",
    "LifecycleState",
    "Limit",
    "LimitTarget",
    "Medication",
    "Operation",
    "PermissionDeniedError",
    "Preparation",
    "PreparationScheme",
    "PreparationStep",
    "Protocol",
    "ProtocolTitle",
    "ProtocolVersion",
    "Range",
    "ReferenceCase",
    "SchemeRegistry",
    "SingleDoseOutcome",
    "SingleDoseScheme",
    "SingleDoseSetup",
    "StandardConcentrationScheme",
    "StateName",
    "StepKind",
    "StockSolution",
    "TwoStepPreparationScheme",
    "UserRole",
    "VersionContent",
    "WeightScope",
    "Workflow",
    "activate_due",
    "default_schemes",
    "describe_weight",
    "diff_contents",
    "evaluate_single_dose",
    "flatten",
    "title_of",
    "usual_range",
]
