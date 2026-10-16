"""The availability gate: no usable, approved version, no numbers (frozen spot)."""

from __future__ import annotations

from datetime import datetime

from doseframe.protocols import EventKind, ProtocolVersion, StateName, Workflow, activate_due
from doseframe.units import DoseframeError
from doseframe.use_cases.ports import (
    Clock,
    NotFoundError,
    ProtocolRepository,
    RepositoryUnavailableError,
)
from doseframe.use_cases.results import Unavailable, UnusableReason


class VersionUnusableError(DoseframeError):
    def __init__(self, unavailable: Unavailable) -> None:
        super().__init__(unavailable.reason.value)
        self.unavailable = unavailable


def activate(repo: ProtocolRepository, protocol_id: str, clock: Clock) -> list[ProtocolVersion]:
    """Run activation for one protocol and save what changed. Call inside a transaction."""
    versions = repo.versions_of(protocol_id)
    changed = activate_due(versions, today=clock.today(), at=clock.now())
    for version in changed:
        repo.save_version(version)
    return versions


def require_workflow(
    version: ProtocolVersion, expected: Workflow, fallback: str
) -> Unavailable | None:
    """The version's scheme must belong to this workflow; otherwise no numbers at all."""
    if version.content.scheme.workflow is expected:
        return None
    return Unavailable(UnusableReason.WRONG_WORKFLOW, fallback)


class AvailabilityGate:
    """Reloads the version before every calculation and refuses anything not Published.

    A superseded version is refused too, so a screen that stayed open never switches silently to
    a newer version (DA-06); the person confirms the new one.
    """

    def __init__(self, repo: ProtocolRepository, clock: Clock, default_fallback: str) -> None:
        self._repo = repo
        self._clock = clock
        self._fallback = default_fallback

    @property
    def fallback_note(self) -> str:
        """What to do instead when no number can be shown."""
        return self._fallback

    def ensure_usable(self, version_id: str) -> ProtocolVersion:
        try:
            with self._repo.transaction():
                version = self._repo.get_version(version_id)
                activate(self._repo, version.protocol_id, self._clock)
                version = self._repo.get_version(version_id)
        except NotFoundError:
            raise self._refuse(UnusableReason.NOT_FOUND) from None
        except RepositoryUnavailableError:
            raise self._refuse(UnusableReason.STORAGE_UNAVAILABLE) from None
        match version.state:
            case StateName.PUBLISHED:
                return version
            case StateName.WITHDRAWN:
                event = version.last_event(EventKind.WITHDRAWN)
                note = event.fallback_note if event and event.fallback_note else self._fallback
                raise self._refuse(UnusableReason.WITHDRAWN, note, event.at if event else None)
            case StateName.SUPERSEDED:
                event = version.last_event(EventKind.SUPERSEDED)
                raise self._refuse(UnusableReason.SUPERSEDED, since=event.at if event else None)
            case _:
                raise self._refuse(UnusableReason.NOT_PUBLISHED)

    def _refuse(
        self, reason: UnusableReason, note: str | None = None, since: datetime | None = None
    ) -> VersionUnusableError:
        return VersionUnusableError(Unavailable(reason, note or self._fallback, since))
