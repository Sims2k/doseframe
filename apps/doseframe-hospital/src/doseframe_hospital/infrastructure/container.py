"""`DoseframeContainer`: the composition root (main component, ring 4).

The only module that knows the concrete classes of every ring. It registers the rounding rules,
assembles the check chain (this hospital adds no check in v1), plugs in the SQLite storage, and
builds the use cases.
"""

from __future__ import annotations

from dataclasses import dataclass

from sqlalchemy import Engine

from doseframe import (
    AvailabilityGate,
    CalculateRateUseCase,
    CalculateSingleDoseUseCase,
    CheckChain,
    CheckRunningPerfusorUseCase,
    Clock,
    MatchProtocolsUseCase,
    ProtocolOffice,
    RoundingPolicyRegistry,
    default_registry,
    default_schemes,
)
from doseframe_hospital.adapters.api.guards import AttemptLimiter, SessionRegistry
from doseframe_hospital.adapters.api.services import ApiServices
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.adapters.persistence.repository import SqlProtocolRepository
from doseframe_hospital.adapters.persistence.users import AccountAdministration, SqlUserDirectory
from doseframe_hospital.infrastructure.database import create_database
from doseframe_hospital.infrastructure.settings import Settings, SystemClock


@dataclass
class DoseframeContainer:
    settings: Settings
    engine: Engine
    clock: Clock
    codec: ContentCodec
    repo: SqlProtocolRepository
    users: SqlUserDirectory
    registry: RoundingPolicyRegistry
    chain: CheckChain
    match: MatchProtocolsUseCase
    calculate: CalculateRateUseCase
    single_dose: CalculateSingleDoseUseCase
    check: CheckRunningPerfusorUseCase
    office: ProtocolOffice

    def services(self) -> ApiServices:
        return ApiServices(
            match=self.match,
            calculate=self.calculate,
            single_dose=self.single_dose,
            check=self.check,
            office=self.office,
            users=self.users,
            accounts=AccountAdministration(self.users),
            codec=self.codec,
            clock=self.clock,
            ward_access_token=self.settings.ward_access_token,
            session_idle_minutes=self.settings.session_idle_minutes,
            sessions=SessionRegistry(),
            attempts=AttemptLimiter(),
        )

    @classmethod
    def build(cls, settings: Settings, clock: Clock | None = None) -> DoseframeContainer:
        engine = create_database(settings.database_url, disposable=settings.disposable_database)
        clock = clock or SystemClock(settings.timezone)
        codec = ContentCodec(default_schemes())
        repo = SqlProtocolRepository(engine, codec)
        users = SqlUserDirectory(engine)
        registry = default_registry()  # "none", "nearest_pump_step", "nearest_step"
        chain = CheckChain()  # mandatory UnitCheck and LimitCheck; no hospital checks in v1
        gate = AvailabilityGate(repo, clock, settings.default_fallback)
        return cls(
            settings=settings,
            engine=engine,
            clock=clock,
            codec=codec,
            repo=repo,
            users=users,
            registry=registry,
            chain=chain,
            match=MatchProtocolsUseCase(repo, clock),
            calculate=CalculateRateUseCase(repo, gate, registry, chain, clock),
            single_dose=CalculateSingleDoseUseCase(repo, gate, registry, chain, clock),
            check=CheckRunningPerfusorUseCase(repo, gate, chain, clock),
            office=ProtocolOffice(repo, users, clock, registry),
        )
