"""What the API needs from the composition root. The container fills it in at startup."""

from __future__ import annotations

from dataclasses import dataclass

from doseframe import (
    CalculateRateUseCase,
    CheckRunningPerfusorUseCase,
    Clock,
    MatchProtocolsUseCase,
    ProtocolOffice,
)
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.adapters.persistence.repository import SqlProtocolRepository
from doseframe_hospital.adapters.persistence.users import SqlUserDirectory


@dataclass(frozen=True, slots=True)
class ApiServices:
    match: MatchProtocolsUseCase
    calculate: CalculateRateUseCase
    check: CheckRunningPerfusorUseCase
    office: ProtocolOffice
    repo: SqlProtocolRepository
    users: SqlUserDirectory
    codec: ContentCodec
    clock: Clock
    ward_access_token: str | None
    session_idle_minutes: int
