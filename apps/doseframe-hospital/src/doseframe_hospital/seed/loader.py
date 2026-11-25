"""Loads the fictitious seed data through the protocol office, so every rule applies to it.

Each protocol is created by an editor, submitted, and approved by a different approver from
today (the development accounts, or two bootstrap accounts nobody can sign in to). Reference
cases therefore have to pass for the seed to load. Runs only on an empty database.
"""

from __future__ import annotations

import json
import secrets
from importlib.resources import files
from typing import Any, Protocol

from sqlalchemy import Engine, delete, insert, select

from doseframe import (
    Clock,
    DeviceProfile,
    ProtocolOffice,
    ProtocolRepository,
    UserRole,
)
from doseframe_hospital.adapters.persistence.codec import ContentCodec
from doseframe_hospital.adapters.persistence.tables import app_meta
from doseframe_hospital.adapters.persistence.users import SqlUserDirectory, parse_roles


class SeedTarget(Protocol):
    """What loading needs from the composition root."""

    @property
    def repo(self) -> ProtocolRepository: ...
    @property
    def office(self) -> ProtocolOffice: ...
    @property
    def users(self) -> SqlUserDirectory: ...
    @property
    def codec(self) -> ContentCodec: ...
    @property
    def clock(self) -> Clock: ...
    @property
    def engine(self) -> Engine: ...


def seed_data() -> dict[str, Any]:
    text = files("doseframe_hospital.seed").joinpath("fictitious.json").read_text("utf-8")
    return json.loads(text)


# Raise this when the seed content changes: a database marked with another version is reset
# (disposable) or refused, so it never keeps an out-of-date seed.
SEED_VERSION = 4


def expected_mark(mode: str) -> str:
    return f"complete:{mode}:v{SEED_VERSION}"


BOOTSTRAP = (
    ("seed-autor", "Seed: Autor", frozenset({UserRole.EDITOR})),
    ("seed-freigabe", "Seed: Freigabe", frozenset({UserRole.APPROVER})),
)


def load_seed(container: SeedTarget, *, dev_accounts: bool = True) -> str:
    if container.repo.list_medications():
        return "the database already holds protocols; nothing loaded"
    data = seed_data()
    if dev_accounts:
        made = {
            u["username"]: container.users.create(
                username=u["username"],
                display_name=u["display_name"],
                password=u["password"],
                roles=parse_roles(u["roles"]),
            )
            for u in data["users"]
        }
        count = _load_protocols(container, data, made["editor"].id, made["approver"].id)
    else:
        # Two accounts nobody can sign in to: random passwords never shown, deactivated even if
        # creating them or seeding fails. Author and approver differ, so the four-eyes history
        # stays true (V2-16).
        created: list[str] = []
        try:
            for name, shown, roles in BOOTSTRAP:
                account = container.users.create(
                    username=name,
                    display_name=shown,
                    password=secrets.token_urlsafe(48),
                    roles=roles,
                )
                created.append(account.id)
            count = _load_protocols(container, data, created[0], created[1])
        finally:
            for user_id in created:
                container.users.change(user_id, active=False)
    mark_seed(container, "dev" if dev_accounts else "bootstrap")
    return f"loaded {count} fictitious protocols"


def mark_seed(container: SeedTarget, mode: str) -> None:
    """Record that seeding finished; written last, so a partial seed has no mark."""
    with container.engine.begin() as conn:
        conn.execute(delete(app_meta).where(app_meta.c.key == "seed"))
        conn.execute(insert(app_meta).values(key="seed", value=expected_mark(mode)))


def seed_mark(container: SeedTarget) -> str | None:
    with container.engine.connect() as conn:
        return conn.execute(select(app_meta.c.value).where(app_meta.c.key == "seed")).scalar()


def _load_protocols(container: SeedTarget, data: dict[str, Any], editor: str, approver: str) -> int:
    office = container.office
    for profile in data["device_profiles"]:
        office.save_device_profile(editor, container.codec.decode(DeviceProfile, profile))
    count = 0
    for med in data["medications"]:
        medication = office.create_medication(
            editor,
            name=med["name"],
            active_ingredient=med["active_ingredient"],
            trade_names=tuple(med["trade_names"]),
        )
        for entry in med["protocols"]:
            content = container.codec.decode_content(entry["content"])
            version = office.create_protocol(
                editor, medication_id=medication.id, name=entry["name"], content=content
            )
            count += 1
            if entry.get("publish"):
                office.submit(editor, version.id)
                office.approve(approver, version.id, effective_from=container.clock.today())
            if "draft" in entry:
                draft = office.derive_draft(editor, version.id)
                office.edit_draft(
                    editor,
                    draft.id,
                    content=draft.content,
                    change_reason=entry["draft"]["change_reason"],
                )
    return count
