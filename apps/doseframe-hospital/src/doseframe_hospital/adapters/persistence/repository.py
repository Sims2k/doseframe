"""`SqlProtocolRepository`: the ProtocolRepository port on SQLite (Adapter, ring 3).

The current connection lives in a context variable, so concurrent requests in different threads
each have their own transaction. Content of a version that has left Draft is never rewritten, and
a version is only saved over the revision it was read at (optimistic locking).
"""

from __future__ import annotations

import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Any
from weakref import WeakKeyDictionary

from sqlalchemy import Connection, Engine, Row, func, insert, select, update
from sqlalchemy.exc import SQLAlchemyError

from doseframe import (
    DeviceProfile,
    DeviceProfileChange,
    EventKind,
    GovernanceError,
    LifecycleEvent,
    Medication,
    NotFoundError,
    Protocol,
    ProtocolVersion,
    RepositoryUnavailableError,
    StateName,
)
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.adapters.persistence.tables import (
    device_profile_changes,
    device_profiles,
    lifecycle_events,
    medications,
    protocol_versions,
    protocols,
)


class ImmutableContentError(GovernanceError):
    """An attempt to change the content of a version that is no longer a Draft."""


class ConcurrentChangeError(GovernanceError):
    """The version was saved by someone else since it was read."""


class SqlProtocolRepository:
    def __init__(self, engine: Engine, codec: ContentCodec | None = None) -> None:
        self._engine = engine
        self._codec = codec or ContentCodec()
        self._connection: ContextVar[Connection | None] = ContextVar(
            f"doseframe_connection_{id(self)}", default=None
        )
        # The revision each loaded version was read at; new versions have none.
        self._revisions: WeakKeyDictionary[ProtocolVersion, int] = WeakKeyDictionary()

    # --- unit of work -----------------------------------------------------------------------

    @contextmanager
    def transaction(self) -> Iterator[None]:
        if self._connection.get() is not None:
            yield
            return
        try:
            with self._engine.begin() as connection:
                token = self._connection.set(connection)
                try:
                    yield
                finally:
                    self._connection.reset(token)
        except SQLAlchemyError as exc:
            raise RepositoryUnavailableError("protocol storage is not available") from exc

    @contextmanager
    def _conn(self) -> Iterator[Connection]:
        current = self._connection.get()
        if current is not None:
            yield current
            return
        with self.transaction():
            connection = self._connection.get()
            assert connection is not None
            yield connection

    def new_id(self) -> str:
        return uuid.uuid4().hex

    # --- medications and protocols ----------------------------------------------------------

    def list_medications(self) -> list[Medication]:
        with self._conn() as c:
            rows = c.execute(select(medications).order_by(medications.c.name)).all()
        return [_medication(r) for r in rows]

    def get_medication(self, medication_id: str) -> Medication:
        with self._conn() as c:
            row = c.execute(select(medications).where(medications.c.id == medication_id)).first()
        if row is None:
            raise NotFoundError(f"medication {medication_id}")
        return _medication(row)

    def add_medication(self, medication: Medication) -> None:
        with self._conn() as c:
            c.execute(
                insert(medications).values(
                    id=medication.id,
                    name=medication.name,
                    active_ingredient=medication.active_ingredient,
                    trade_names=list(medication.trade_names),
                )
            )

    def list_protocols(self, medication_id: str | None = None) -> list[Protocol]:
        query = select(protocols).order_by(protocols.c.name)
        if medication_id is not None:
            query = query.where(protocols.c.medication_id == medication_id)
        with self._conn() as c:
            return [Protocol(r.id, r.medication_id, r.name) for r in c.execute(query).all()]

    def get_protocol(self, protocol_id: str) -> Protocol:
        with self._conn() as c:
            row = c.execute(select(protocols).where(protocols.c.id == protocol_id)).first()
        if row is None:
            raise NotFoundError(f"protocol {protocol_id}")
        return Protocol(row.id, row.medication_id, row.name)

    def add_protocol(self, protocol: Protocol) -> None:
        with self._conn() as c:
            c.execute(
                insert(protocols).values(
                    id=protocol.id, medication_id=protocol.medication_id, name=protocol.name
                )
            )

    # --- versions ---------------------------------------------------------------------------

    def versions_of(self, protocol_id: str) -> list[ProtocolVersion]:
        with self._conn() as c:
            rows = c.execute(
                select(protocol_versions)
                .where(protocol_versions.c.protocol_id == protocol_id)
                .order_by(protocol_versions.c.number)
            ).all()
            return [self._version(c, r) for r in rows]

    def get_version(self, version_id: str) -> ProtocolVersion:
        with self._conn() as c:
            row = c.execute(
                select(protocol_versions).where(protocol_versions.c.id == version_id)
            ).first()
            if row is None:
                raise NotFoundError(f"version {version_id}")
            return self._version(c, row)

    def save_version(self, version: ProtocolVersion) -> None:
        content = self._codec.encode(version.content)
        values: dict[str, Any] = {
            "protocol_id": version.protocol_id,
            "number": version.number,
            "state": version.state.value,
            "author": version.author,
            "reviewer": version.reviewer,
            "based_on": version.based_on,
            "change_reason": version.change_reason,
            "effective_from": version.effective_from,
            "review_due": version.content.review_due,
            "content": content,
        }
        with self._conn() as c:
            row = c.execute(
                select(
                    protocol_versions.c.state,
                    protocol_versions.c.content,
                    protocol_versions.c.revision,
                ).where(protocol_versions.c.id == version.id)
            ).first()
            if row is None:
                c.execute(insert(protocol_versions).values(id=version.id, revision=1, **values))
                revision = 1
            else:
                if row.state != StateName.DRAFT.value and row.content != content:
                    raise ImmutableContentError(f"version {version.id} is {row.state}")
                read_at = self._revisions.get(version, row.revision)
                updated = c.execute(
                    update(protocol_versions)
                    .where(
                        protocol_versions.c.id == version.id,
                        protocol_versions.c.revision == read_at,
                    )
                    .values(revision=read_at + 1, **values)
                )
                if updated.rowcount != 1:
                    raise ConcurrentChangeError(f"version {version.id} was changed meanwhile")
                revision = read_at + 1
            self._append_events(c, version)
        self._revisions[version] = revision

    def _append_events(self, c: Connection, version: ProtocolVersion) -> None:
        stored = c.execute(
            select(lifecycle_events.c.seq).where(lifecycle_events.c.version_id == version.id)
        ).all()
        for seq, event in enumerate(version.events):
            if seq < len(stored):
                continue
            c.execute(
                insert(lifecycle_events).values(
                    version_id=version.id,
                    seq=seq,
                    kind=event.kind.value,
                    at=event.at,
                    actor=event.actor,
                    reason=event.reason,
                    effective_from=event.effective_from,
                    fallback_note=event.fallback_note,
                )
            )

    def _version(self, c: Connection, row: Row[Any]) -> ProtocolVersion:
        events = c.execute(
            select(lifecycle_events)
            .where(lifecycle_events.c.version_id == row.id)
            .order_by(lifecycle_events.c.seq)
        ).all()
        version = ProtocolVersion(
            id=row.id,
            protocol_id=row.protocol_id,
            number=row.number,
            author=row.author,
            content=self._codec.decode_content(row.content),
            based_on=row.based_on,
            change_reason=row.change_reason,
            reviewer=row.reviewer,
            effective_from=row.effective_from,
            state=StateName(row.state),
            events=tuple(
                LifecycleEvent(
                    EventKind(e.kind),
                    e.at,
                    e.actor,
                    e.reason,
                    e.effective_from,
                    e.fallback_note,
                )
                for e in events
            ),
        )
        self._revisions[version] = row.revision
        return version

    # --- device profiles --------------------------------------------------------------------

    def get_device_profile(self, profile_id: str) -> DeviceProfile | None:
        with self._conn() as c:
            row = c.execute(
                select(device_profiles).where(device_profiles.c.id == profile_id)
            ).first()
        return self._codec.decode(DeviceProfile, row.content, "device") if row else None

    def list_device_profiles(self) -> list[DeviceProfile]:
        with self._conn() as c:
            rows = c.execute(select(device_profiles).order_by(device_profiles.c.name)).all()
        return [self._codec.decode(DeviceProfile, r.content, "device") for r in rows]

    def save_device_profile(self, change: DeviceProfileChange) -> None:
        profile = change.profile
        values = {"name": profile.name, "content": self._codec.encode(profile)}
        with self._conn() as c:
            exists = c.execute(
                select(device_profiles.c.id).where(device_profiles.c.id == profile.id)
            ).first()
            if exists:
                c.execute(
                    update(device_profiles)
                    .where(device_profiles.c.id == profile.id)
                    .values(**values)
                )
            else:
                c.execute(insert(device_profiles).values(id=profile.id, **values))
            seq = c.execute(
                select(func.count()).where(device_profile_changes.c.profile_id == profile.id)
            ).scalar_one()
            c.execute(
                insert(device_profile_changes).values(
                    profile_id=profile.id,
                    seq=seq,
                    at=change.at,
                    actor=change.actor,
                    content=values["content"],
                )
            )

    def device_profile_history(self, profile_id: str) -> list[DeviceProfileChange]:
        with self._conn() as c:
            rows = c.execute(
                select(device_profile_changes)
                .where(device_profile_changes.c.profile_id == profile_id)
                .order_by(device_profile_changes.c.seq)
            ).all()
        return [
            DeviceProfileChange(
                self._codec.decode(DeviceProfile, r.content, "device"), r.at, r.actor
            )
            for r in rows
        ]


def _medication(row: Row[Any]) -> Medication:
    return Medication(row.id, row.name, row.active_ingredient, tuple(row.trade_names))
