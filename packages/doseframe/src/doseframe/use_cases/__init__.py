"""Use cases: what a user can ask the system to do, and the ports they need from outside."""

from __future__ import annotations

from doseframe.use_cases.clinical import (
    CalculateRateUseCase,
    CalculationRequest,
    CheckRunningPerfusorUseCase,
    MatchProtocolsUseCase,
    ReverseCheckRequest,
)
from doseframe.use_cases.gate import AvailabilityGate, VersionUnusableError, activate
from doseframe.use_cases.governance import (
    Evaluation,
    OpenChangeExistsError,
    ProtocolOffice,
    ProtocolOverview,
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
    Unavailable,
    UnusableReason,
    VersionRef,
)

__all__ = [
    "AvailabilityGate",
    "CalculateRateUseCase",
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
    "Unavailable",
    "UnusableReason",
    "UserDirectory",
    "VersionOverview",
    "VersionRef",
    "VersionUnusableError",
    "activate",
]
