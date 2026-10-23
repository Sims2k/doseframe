"""Seeding at start-up that holds to the configured mode (P-14).

A database seeded in development mode must never keep its development accounts when hosting is
configured: it is reset when the database is disposable, and refused otherwise.
"""

from __future__ import annotations

from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.database import reset_disposable
from doseframe_hospital.infrastructure.settings import Settings
from doseframe_hospital.seed.loader import expected_mark, load_seed, seed_data, seed_mark


class SeedStateError(RuntimeError):
    """The database's seed does not match the configured mode, and resetting is not allowed."""


DEV_ACCOUNTS = tuple((u["username"], u["password"]) for u in seed_data()["users"])


def _development_account_present(container: DoseframeContainer) -> bool:
    """A development account is one that still signs in with its published seed password."""
    return any(container.users.authenticate(name, pw) for name, pw in DEV_ACCOUNTS)


def ensure_seed(container: DoseframeContainer, settings: Settings) -> str:
    mode = "dev" if settings.seed_dev_accounts else "bootstrap"
    mark = seed_mark(container)
    dev_present = _development_account_present(container)
    # Any account, device profile or medication without a mark is leftover of an unfinished seed.
    has_content = bool(
        container.users.all()
        or container.repo.list_device_profiles()
        or container.repo.list_medications()
    )
    if mark == expected_mark(mode) and not (mode == "bootstrap" and dev_present):
        return "seed already complete"
    if mark is None and not has_content:
        return load_seed(container, dev_accounts=settings.seed_dev_accounts)
    if not settings.disposable_database:
        raise SeedStateError(
            f"database seed mark is {mark or 'incomplete'!r}, configured {expected_mark(mode)!r}; "
            "reset the database to reseed it"
        )
    container.engine.dispose()
    reset_disposable(settings.database_url)
    fresh = DoseframeContainer.build(settings, container.clock)
    try:
        return load_seed(fresh, dev_accounts=settings.seed_dev_accounts)
    finally:
        fresh.engine.dispose()
