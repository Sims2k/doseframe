"""Medications, protocols, and the people who act on them."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import StrEnum


@dataclass(frozen=True, slots=True)
class Medication:
    id: str
    name: str
    active_ingredient: str
    trade_names: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Protocol:
    """The identity of a protocol: one medication, one named rule. Its content is versioned."""

    id: str
    medication_id: str
    name: str


class UserRole(StrEnum):
    EDITOR = "editor"  # drafts and submits protocol versions
    APPROVER = "approver"  # reviews, approves and withdraws (a physician in this hospital)
    ADMIN = "admin"  # manages accounts; grants no right over medical content


@dataclass(frozen=True, slots=True)
class Actor:
    """A person acting in the protocol office, with the roles the user directory gives them."""

    user_id: str
    roles: frozenset[UserRole] = field(default_factory=frozenset)

    def has(self, role: UserRole) -> bool:
        return role in self.roles
