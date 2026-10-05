"""Accounts for the protocol office: the UserDirectory port and account administration.

Passwords are stored as argon2 hashes. A deactivated account is unknown to the directory, so it
can no longer act, but its name stays in the history of the versions it touched.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import Engine, Row, insert, select, update
from sqlalchemy.exc import IntegrityError

from doseframe import Actor, DoseframeError, NotFoundError, UserRole
from doseframe_hospital.adapters.persistence.tables import users

MIN_PASSWORD_LENGTH = 10


class AccountError(DoseframeError):
    """An account could not be created or changed."""


@dataclass(frozen=True, slots=True)
class Account:
    id: str
    username: str
    display_name: str
    roles: frozenset[UserRole]
    active: bool


class SqlUserDirectory:
    def __init__(self, engine: Engine) -> None:
        self._engine = engine
        self._hasher = PasswordHasher()

    # --- the port ---------------------------------------------------------------------------

    def get_actor(self, user_id: str) -> Actor:
        account = self.get(user_id)
        if not account.active:
            raise NotFoundError(f"user {user_id}")
        return Actor(account.id, account.roles)

    # --- login ------------------------------------------------------------------------------

    def authenticate(self, username: str, password: str) -> Account | None:
        with self._engine.connect() as c:
            row = c.execute(select(users).where(users.c.username == username)).first()
        if row is None:
            self._hasher.hash(password)  # same work either way: no hint which usernames exist
            return None
        try:
            self._hasher.verify(row.password_hash, password)
        except (VerificationError, InvalidHashError):
            return None
        account = _account(row)
        return account if account.active else None

    # --- administration ---------------------------------------------------------------------

    def get(self, user_id: str) -> Account:
        with self._engine.connect() as c:
            row = c.execute(select(users).where(users.c.id == user_id)).first()
        if row is None:
            raise NotFoundError(f"user {user_id}")
        return _account(row)

    def all(self) -> list[Account]:
        with self._engine.connect() as c:
            return [_account(r) for r in c.execute(select(users).order_by(users.c.username))]

    def create(
        self, *, username: str, display_name: str, password: str, roles: frozenset[UserRole]
    ) -> Account:
        if not username.strip() or not display_name.strip():
            raise AccountError("username and display name are required")
        _check_password(password)
        account = Account(uuid.uuid4().hex, username.strip(), display_name.strip(), roles, True)
        try:
            with self._engine.begin() as c:
                c.execute(
                    insert(users).values(
                        id=account.id,
                        username=account.username,
                        display_name=account.display_name,
                        password_hash=self._hasher.hash(password),
                        roles=sorted(r.value for r in roles),
                        active=True,
                    )
                )
        except IntegrityError:
            raise AccountError(f"the username {username!r} is taken") from None
        return account

    def change(
        self,
        user_id: str,
        *,
        roles: frozenset[UserRole] | None = None,
        active: bool | None = None,
        password: str | None = None,
    ) -> Account:
        self.get(user_id)
        values: dict[str, object] = {}
        if roles is not None:
            values["roles"] = sorted(r.value for r in roles)
        if active is not None:
            values["active"] = active
        if password is not None:
            _check_password(password)
            values["password_hash"] = self._hasher.hash(password)
        if values:
            with self._engine.begin() as c:
                c.execute(update(users).where(users.c.id == user_id).values(**values))
        return self.get(user_id)


def _check_password(password: str) -> None:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise AccountError(f"a password needs at least {MIN_PASSWORD_LENGTH} characters")


def _account(row: Row[Any]) -> Account:
    return Account(
        id=row.id,
        username=row.username,
        display_name=row.display_name,
        roles=frozenset(UserRole(r) for r in row.roles),
        active=bool(row.active),
    )
