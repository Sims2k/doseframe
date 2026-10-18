"""The SQLite repository: the ProtocolRepository port on a real database."""

from __future__ import annotations

from dataclasses import replace
from pathlib import Path

import pytest
from sqlalchemy import create_engine

from doseframe import (
    DeviceProfileChange,
    EventKind,
    Medication,
    NotFoundError,
    Protocol,
    RepositoryUnavailableError,
    StateName,
)
from doseframe_hospital.adapters.persistence.repository import (
    ConcurrentChangeError,
    ImmutableContentError,
    SqlProtocolRepository,
)
from doseframe_hospital.infrastructure.container import DoseframeContainer


def published(container: DoseframeContainer) -> str:
    rows = [
        v
        for p in container.repo.list_protocols()
        for v in container.repo.versions_of(p.id)
        if v.state is StateName.PUBLISHED
    ]
    return rows[0].id


def test_versions_survive_the_round_trip(container: DoseframeContainer) -> None:
    version = container.repo.get_version(published(container))
    assert version.state is StateName.PUBLISHED
    assert [e.kind for e in version.events] == [
        EventKind.CREATED,
        EventKind.SUBMITTED,
        EventKind.APPROVED,
        EventKind.PUBLISHED,
    ]
    assert version.events[0].at.tzinfo is not None or version.events[0].at.year == 2026
    assert version.content.fictitious


def test_content_of_a_published_version_is_never_rewritten(container: DoseframeContainer) -> None:
    version = container.repo.get_version(published(container))
    version._content = replace(version.content, notes=("tampered",))
    with pytest.raises(ImmutableContentError):
        container.repo.save_version(version)
    assert container.repo.get_version(version.id).content.notes != ("tampered",)


def test_a_stale_copy_cannot_overwrite_a_newer_save(container: DoseframeContainer) -> None:
    """Optimistic locking: two people read the same version, the second save is refused."""
    mine = container.repo.get_version(published(container))
    theirs = container.repo.get_version(mine.id)
    container.repo.save_version(theirs)
    with pytest.raises(ConcurrentChangeError):
        container.repo.save_version(mine)
    container.repo.save_version(theirs)  # the newest copy goes on saving


def test_names_for_display(container: DoseframeContainer) -> None:
    editor = next(a for a in container.users.all() if a.username == "editor")
    assert container.users.display_names([editor.id, "gone"]) == {editor.id: "Demo editor"}
    assert container.users.display_names([]) == {}


def test_a_failed_transaction_leaves_nothing(container: DoseframeContainer) -> None:
    before = len(container.repo.list_medications())

    def fail() -> None:
        with container.repo.transaction():
            container.repo.add_medication(Medication("m-x", "X", "x"))
            raise RuntimeError

    with pytest.raises(RuntimeError):
        fail()
    assert len(container.repo.list_medications()) == before


def test_not_found(container: DoseframeContainer) -> None:
    for call in (
        lambda: container.repo.get_version("nope"),
        lambda: container.repo.get_protocol("nope"),
        lambda: container.repo.get_medication("nope"),
    ):
        with pytest.raises(NotFoundError):
            call()
    assert container.repo.get_device_profile("nope") is None


def test_storage_failure_is_reported_as_unavailable(tmp_path: Path) -> None:
    repo = SqlProtocolRepository(create_engine(f"sqlite:///{tmp_path / 'missing' / 'x.db'}"))
    with pytest.raises(RepositoryUnavailableError):
        repo.list_medications()
    with pytest.raises(RepositoryUnavailableError), repo.transaction():
        pass


def test_protocols_by_medication(container: DoseframeContainer) -> None:
    med = container.repo.list_medications()[0]
    protocols = container.repo.list_protocols(med.id)
    assert protocols
    assert all(isinstance(p, Protocol) and p.medication_id == med.id for p in protocols)


def test_device_profiles_are_updated_in_place(container: DoseframeContainer) -> None:
    profile = next(p for p in container.repo.list_device_profiles() if p.id == "perfusor-space-50")
    renamed = replace(profile, name="Renamed pump")
    at = container.clock.now()
    container.repo.save_device_profile(DeviceProfileChange(renamed, at, "someone"))
    assert renamed in container.repo.list_device_profiles()
    history = container.repo.device_profile_history(profile.id)
    assert [(c.profile.name, c.actor) for c in history][-1] == ("Renamed pump", "someone")
    assert len(history) == 2  # the seed saved it first
