"""Seeding enforces its mode: development or bootstrap accounts, never a mix (V2-13, V2-16)."""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from app_support import FakeClock
from sqlalchemy import update

from doseframe import StateName, UserRole
from doseframe_hospital.adapters.persistence.tables import app_meta
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.seeding import SeedStateError, ensure_seed
from doseframe_hospital.infrastructure.settings import Settings
from doseframe_hospital.seed import loader
from doseframe_hospital.seed.loader import expected_mark, load_seed, seed_mark


@pytest.fixture
def empty(settings: Settings, clock: FakeClock) -> DoseframeContainer:
    return DoseframeContainer.build(settings, clock)


def test_hosted_seed_has_no_development_accounts(empty: DoseframeContainer) -> None:  # AT-23
    load_seed(empty, dev_accounts=False)
    accounts = empty.users.all()
    assert {a.username for a in accounts} == {"seed-autor", "seed-freigabe"}
    assert all(not a.active for a in accounts)
    assert empty.users.authenticate("seed-autor", "") is None


def test_hosted_seed_keeps_four_eyes_and_publishes_everything(empty: DoseframeContainer) -> None:
    load_seed(empty, dev_accounts=False)
    for protocol in empty.repo.list_protocols():
        versions = empty.repo.versions_of(protocol.id)
        assert any(v.state is StateName.PUBLISHED for v in versions)
        for version in versions:
            if version.reviewer is not None:
                assert version.reviewer != version.author


def test_second_start_changes_nothing(settings: Settings, clock: FakeClock) -> None:
    hosted = replace(settings, seed_dev_accounts=False, disposable_database=True)
    first = DoseframeContainer.build(hosted, clock)
    ensure_seed(first, hosted)
    count = len(first.repo.list_protocols())
    second = DoseframeContainer.build(hosted, clock)
    assert ensure_seed(second, hosted) == "seed already complete"
    assert len(second.repo.list_protocols()) == count
    assert all(not a.active for a in second.users.all())


def test_a_development_database_is_reset_for_hosting(settings: Settings, clock: FakeClock) -> None:
    dev = DoseframeContainer.build(settings, clock)
    load_seed(dev, dev_accounts=True)
    dev.engine.dispose()
    hosted = replace(settings, seed_dev_accounts=False, disposable_database=True)
    ensure_seed(DoseframeContainer.build(hosted, clock), hosted)
    fresh = DoseframeContainer.build(hosted, clock)
    assert {a.username for a in fresh.users.all()} == {"seed-autor", "seed-freigabe"}


def test_a_development_database_is_refused_when_not_disposable(
    settings: Settings, clock: FakeClock
) -> None:
    dev = DoseframeContainer.build(settings, clock)
    load_seed(dev, dev_accounts=True)
    hosted = replace(settings, seed_dev_accounts=False, disposable_database=False)
    with pytest.raises(SeedStateError):
        ensure_seed(DoseframeContainer.build(hosted, clock), hosted)


def _fail_after_first_medication(
    container: Any, data: dict[str, Any], editor: str, approver: str
) -> int:
    container.office.create_medication(editor, name="Half", active_ingredient="half")
    raise RuntimeError("simulated failure")


def test_a_partial_seed_deactivates_bootstrap_and_is_detected(
    settings: Settings, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    hosted = replace(settings, seed_dev_accounts=False, disposable_database=False)
    container = DoseframeContainer.build(hosted, clock)
    monkeypatch.setattr(loader, "_load_protocols", _fail_after_first_medication)
    with pytest.raises(RuntimeError):
        load_seed(container, dev_accounts=False)
    assert all(not a.active for a in container.users.all())
    assert seed_mark(container) is None
    with pytest.raises(SeedStateError):
        ensure_seed(DoseframeContainer.build(hosted, clock), hosted)


def test_seed_contains_midazolam(empty: DoseframeContainer) -> None:
    load_seed(empty)
    assert "Midazolam (fictitious)" in {m.name for m in empty.repo.list_medications()}


def _fail_in_profiles(container: Any, data: dict[str, Any], editor: str, approver: str) -> int:
    raise RuntimeError("simulated failure before any medication")


def test_a_failure_before_the_first_medication_is_detected(
    settings: Settings, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    hosted = replace(settings, seed_dev_accounts=False, disposable_database=False)
    container = DoseframeContainer.build(hosted, clock)
    monkeypatch.setattr(loader, "_load_protocols", _fail_in_profiles)
    with pytest.raises(RuntimeError):
        load_seed(container, dev_accounts=False)
    assert container.repo.list_medications() == []
    refused = DoseframeContainer.build(hosted, clock)
    with pytest.raises(SeedStateError):
        ensure_seed(refused, hosted)
    refused.engine.dispose()
    container.engine.dispose()
    monkeypatch.undo()
    disposable = replace(hosted, disposable_database=True)
    ensure_seed(DoseframeContainer.build(disposable, clock), disposable)
    assert seed_mark(DoseframeContainer.build(disposable, clock)) == expected_mark("bootstrap")


def test_a_real_admin_account_is_not_a_development_account(
    settings: Settings, clock: FakeClock
) -> None:
    hosted = replace(settings, seed_dev_accounts=False, disposable_database=False)
    first = DoseframeContainer.build(hosted, clock)
    ensure_seed(first, hosted)
    first.users.create(
        username="admin",
        display_name="Real admin",
        password="a-real-long-password",
        roles=frozenset({UserRole.ADMIN}),
    )
    second = DoseframeContainer.build(hosted, clock)
    assert ensure_seed(second, hosted) == "seed already complete"
    assert "admin" in {a.username for a in second.users.all()}


def test_a_failure_creating_the_second_account_deactivates_the_first(
    settings: Settings, clock: FakeClock, monkeypatch: pytest.MonkeyPatch
) -> None:
    container = DoseframeContainer.build(settings, clock)
    real_create = container.users.create

    def create(**kwargs: Any) -> Any:
        if kwargs["username"] == "seed-freigabe":
            raise RuntimeError("simulated failure")
        return real_create(**kwargs)

    monkeypatch.setattr(container.users, "create", create)
    with pytest.raises(RuntimeError):
        load_seed(container, dev_accounts=False)
    accounts = container.users.all()
    assert [a.username for a in accounts] == ["seed-autor"]
    assert not accounts[0].active


def test_an_old_seed_version_is_reset_and_reloaded(settings: Settings, clock: FakeClock) -> None:
    old = DoseframeContainer.build(settings, clock)
    load_seed(old, dev_accounts=True)
    with old.engine.begin() as conn:
        conn.execute(update(app_meta).where(app_meta.c.key == "seed").values(value="complete:dev"))
    old.engine.dispose()
    disposable = replace(settings, disposable_database=True)
    assert ensure_seed(DoseframeContainer.build(disposable, clock), disposable) == (
        "loaded 10 fictitious protocols"
    )
    fresh = DoseframeContainer.build(disposable, clock)
    assert seed_mark(fresh) == expected_mark("dev")
    assert len(fresh.repo.list_protocols()) == 10


def test_an_old_seed_version_is_refused_when_not_disposable(
    settings: Settings, clock: FakeClock
) -> None:
    old = DoseframeContainer.build(settings, clock)
    load_seed(old, dev_accounts=True)
    with old.engine.begin() as conn:
        conn.execute(update(app_meta).where(app_meta.c.key == "seed").values(value="complete:dev"))
    with pytest.raises(SeedStateError, match=r"complete:dev.*complete:dev:v"):
        ensure_seed(DoseframeContainer.build(settings, clock), settings)
