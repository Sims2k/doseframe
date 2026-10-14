"""Ports: what the use cases need from outside, declared here and implemented by adapters."""

from __future__ import annotations

from contextlib import AbstractContextManager
from datetime import date, datetime
from typing import Protocol

from doseframe.protocols import DeviceProfile, DeviceProfileChange, Medication, ProtocolVersion
from doseframe.protocols import Protocol as ClinicalProtocol
from doseframe.protocols.model import Actor
from doseframe.units import DoseframeError


class NotFoundError(DoseframeError):
    """The requested medication, protocol, version or user does not exist."""


class RepositoryUnavailableError(DoseframeError):
    """The storage cannot be reached or read. No result may be given without it (BE-06)."""


class ProtocolRepository(Protocol):
    """Stores protocol content: medications, protocols, versions and device profiles.

    It never stores anything about an individual calculation.
    """

    def transaction(self) -> AbstractContextManager[None]:
        """A unit of work: everything inside is saved together or not at all."""
        ...

    def new_id(self) -> str: ...

    def list_medications(self) -> list[Medication]: ...

    def get_medication(self, medication_id: str) -> Medication: ...

    def add_medication(self, medication: Medication) -> None: ...

    def list_protocols(self, medication_id: str | None = None) -> list[ClinicalProtocol]: ...

    def get_protocol(self, protocol_id: str) -> ClinicalProtocol: ...

    def add_protocol(self, protocol: ClinicalProtocol) -> None: ...

    def versions_of(self, protocol_id: str) -> list[ProtocolVersion]: ...

    def get_version(self, version_id: str) -> ProtocolVersion: ...

    def save_version(self, version: ProtocolVersion) -> None: ...

    def get_device_profile(self, profile_id: str) -> DeviceProfile | None: ...

    def list_device_profiles(self) -> list[DeviceProfile]: ...

    def save_device_profile(self, change: DeviceProfileChange) -> None:
        """Stores the profile and keeps the change in its history."""
        ...

    def device_profile_history(self, profile_id: str) -> list[DeviceProfileChange]: ...


class UserDirectory(Protocol):
    def get_actor(self, user_id: str) -> Actor:
        """The person with their current roles; raises NotFoundError for an unknown user."""
        ...


class Clock(Protocol):
    def today(self) -> date: ...

    def now(self) -> datetime: ...
