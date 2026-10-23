"""Use cases: what a user can ask the system to do, and the ports they need from outside."""

from __future__ import annotations

from doseframe.use_cases.clinical import (
    CalculateRateUseCase,
    CalculateSingleDoseUseCase,
    CalculationRequest,
    CheckRunningPerfusorUseCase,
    MatchProtocolsUseCase,
    ReverseCheckRequest,
    SingleDoseRequest,
)
from doseframe.use_cases.gate import AvailabilityGate, VersionUnusableError, activate
from doseframe.use_cases.governance import (
    ApprovalReasons,
    Evaluation,
    OpenChangeExistsError,
    ProtocolOffice,
    ProtocolOverview,
    VersionDetail,
    VersionOverview,
)
from doseframe.use_cases.ports import (
    Clock,
    NotFoundError,
    ProtocolRepository,
    RepositoryUnavailableError,
    UserDirectory,
)
from doseframe.use_cases.results import (
    CalculationResult,
    ConcentrationSource,
    ProtocolMatch,
    ReverseCheckResult,
    SingleDoseResult,
    Unavailable,
    UnusableReason,
    VersionRef,
)

__all__ = [
    "ApprovalReasons",
    "AvailabilityGate",
    "CalculateRateUseCase",
    "CalculateSingleDoseUseCase",
    "CalculationRequest",
    "CalculationResult",
    "CheckRunningPerfusorUseCase",
    "Clock",
    "ConcentrationSource",
    "Evaluation",
    "MatchProtocolsUseCase",
    "NotFoundError",
    "OpenChangeExistsError",
    "ProtocolMatch",
    "ProtocolOffice",
    "ProtocolOverview",
    "ProtocolRepository",
    "RepositoryUnavailableError",
    "ReverseCheckRequest",
    "ReverseCheckResult",
    "SingleDoseRequest",
    "SingleDoseResult",
    "Unavailable",
    "UnusableReason",
    "UserDirectory",
    "VersionDetail",
    "VersionOverview",
    "VersionRef",
    "VersionUnusableError",
    "activate",
]
