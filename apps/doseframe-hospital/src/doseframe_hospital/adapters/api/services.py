"""What the API needs from the composition root. The container fills it in at startup."""

from __future__ import annotations

from dataclasses import dataclass

from doseframe import (
    CalculateRateUseCase,
    CalculateSingleDoseUseCase,
    CheckRunningPerfusorUseCase,
    Clock,
    MatchProtocolsUseCase,
    ProtocolOffice,
)
from doseframe_hospital.adapters.api.guards import AttemptLimiter, SessionRegistry
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.adapters.persistence.users import AccountAdministration, SqlUserDirectory


@dataclass(frozen=True, slots=True)
class ApiServices:
    match: MatchProtocolsUseCase
    calculate: CalculateRateUseCase
    single_dose: CalculateSingleDoseUseCase
    check: CheckRunningPerfusorUseCase
    office: ProtocolOffice
    users: SqlUserDirectory
    accounts: AccountAdministration
    codec: ContentCodec
    clock: Clock
    ward_access_token: str | None
    session_idle_minutes: int
    sessions: SessionRegistry
    attempts: AttemptLimiter
