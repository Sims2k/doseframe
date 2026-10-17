"""Test doubles for the ports: an in-memory repository, a fixed clock, a user directory.

The repository stores deep copies, so a use case that forgets to save is caught by the tests.
"""

from __future__ import annotations

import copy
import itertools
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta

from doseframe.protocols import (
    Actor,
    DeviceProfile,
    DeviceProfileChange,
    Medication,
    Protocol,
    ProtocolVersion,
    StateName,
    VersionContent,
)
from doseframe.use_cases import NotFoundError, RepositoryUnavailableError


class MemoryRepository:
    def __init__(self) -> None:
        self.medications: dict[str, Medication] = {}
        self.protocols: dict[str, Protocol] = {}
        self.versions: dict[str, ProtocolVersion] = {}
        self.devices: dict[str, DeviceProfile] = {}
        self.device_changes: list[DeviceProfileChange] = []
        self.unavailable = False
        self._ids = itertools.count(100)

    @contextmanager
    def transaction(self) -> Iterator[None]:
        self._check()
        snapshot = copy.deepcopy(
            (self.medications, self.protocols, self.versions, self.devices, self.device_changes)
        )
        try:
            yield
        except BaseException:
            (
                self.medications,
                self.protocols,
                self.versions,
                self.devices,
                self.device_changes,
            ) = snapshot
            raise

    def new_id(self) -> str:
        return f"id{next(self._ids)}"

    def list_medications(self) -> list[Medication]:
        self._check()
        return list(self.medications.values())

    def get_medication(self, medication_id: str) -> Medication:
        return self._get(self.medications, medication_id)

    def add_medication(self, medication: Medication) -> None:
        self.medications[medication.id] = medication

    def list_protocols(self, medication_id: str | None = None) -> list[Protocol]:
        self._check()
        return [p for p in self.protocols.values() if medication_id in (None, p.medication_id)]

    def get_protocol(self, protocol_id: str) -> Protocol:
        return self._get(self.protocols, protocol_id)

    def add_protocol(self, protocol: Protocol) -> None:
        self.protocols[protocol.id] = protocol

    def add_protocol_for_test(
        self, medication_id: str, name: str, content: VersionContent
    ) -> ProtocolVersion:
        """Store a published version directly, bypassing approval (matching tests only)."""
        protocol = Protocol(self.new_id(), medication_id, name)
        self.protocols[protocol.id] = protocol
        version = ProtocolVersion(
            id=self.new_id(),
            protocol_id=protocol.id,
            number=1,
            author="test",
            content=content,
            state=StateName.PUBLISHED,
            effective_from=date(2000, 1, 1),
        )
        self.versions[version.id] = version
        return version

    def versions_of(self, protocol_id: str) -> list[ProtocolVersion]:
        self._check()
        return [copy.deepcopy(v) for v in self.versions.values() if v.protocol_id == protocol_id]

    def get_version(self, version_id: str) -> ProtocolVersion:
        return copy.deepcopy(self._get(self.versions, version_id))

    def save_version(self, version: ProtocolVersion) -> None:
        self._check()
        self.versions[version.id] = copy.deepcopy(version)

    def get_device_profile(self, profile_id: str) -> DeviceProfile | None:
        self._check()
        return self.devices.get(profile_id)

    def list_device_profiles(self) -> list[DeviceProfile]:
        return list(self.devices.values())

    def save_device_profile(self, change: DeviceProfileChange) -> None:
        self.devices[change.profile.id] = change.profile
        self.device_changes.append(change)

    def delete_device_profile_for_test(self, profile_id: str) -> None:
        del self.devices[profile_id]

    def device_profile_history(self, profile_id: str) -> list[DeviceProfileChange]:
        return [c for c in self.device_changes if c.profile.id == profile_id]

    def _get[T](self, table: dict[str, T], key: str) -> T:
        self._check()
        try:
            return table[key]
        except KeyError:
            raise NotFoundError(key) from None

    def _check(self) -> None:
        if self.unavailable:
            raise RepositoryUnavailableError("storage down")


@dataclass
class FixedClock:
    current: date

    def today(self) -> date:
        return self.current

    def now(self) -> datetime:
        return datetime.combine(self.current, time(9), tzinfo=UTC)

    def advance(self, days: int) -> None:
        self.current += timedelta(days=days)


@dataclass
class Directory:
    actors: dict[str, Actor] = field(default_factory=dict)

    def get_actor(self, user_id: str) -> Actor:
        try:
            return self.actors[user_id]
        except KeyError:
            raise NotFoundError(user_id) from None
