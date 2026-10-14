"""Loads the fictitious seed data through the protocol office, so every rule applies to it.

Each protocol is created by the demo editor, submitted, and approved by the demo approver from
today; reference cases therefore have to pass for the seed to load. Runs only on an empty
database.
"""

from __future__ import annotations

import json
from importlib.resources import files
from typing import Any, Protocol

from doseframe import Clock, DeviceProfile, ProtocolOffice, ProtocolRepository
from doseframe_hospital.adapters.persistence.codec import ContentCodec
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


def seed_data() -> dict[str, Any]:
    text = files("doseframe_hospital.seed").joinpath("fictitious.json").read_text("utf-8")
    return json.loads(text)


def load_seed(container: SeedTarget) -> str:
    if container.repo.list_medications():
        return "the database already holds protocols; nothing loaded"
    data = seed_data()
    accounts = {}
    for user in data["users"]:
        accounts[user["username"]] = container.users.create(
            username=user["username"],
            display_name=user["display_name"],
            password=user["password"],
            roles=parse_roles(user["roles"]),
        )
    editor, approver = accounts["editor"].id, accounts["approver"].id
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
    return f"loaded {count} fictitious protocols and {len(accounts)} development accounts"
