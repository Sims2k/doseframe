"""Accounts for the protocol office: the UserDirectory port and account administration.

Passwords are stored as argon2 hashes. A deactivated account is unknown to the directory, so it
can no longer act, but its name stays in the history of the versions it touched.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError
from sqlalchemy import Engine, Row, insert, select, update
from sqlalchemy.exc import IntegrityError

from doseframe import Actor, DoseframeError, NotFoundError, PermissionDeniedError, UserRole
from doseframe_hospital.adapters.persistence.tables import users

MIN_PASSWORD_LENGTH = 10


class AccountError(DoseframeError):
    """An account could not be created or changed."""


class SelfLockoutError(AccountError):
    """An admin cannot deactivate their own account or take away their own admin role."""


def parse_roles(values: Iterable[str]) -> frozenset[UserRole]:
    try:
        return frozenset(UserRole(v.strip()) for v in values if v.strip())
    except ValueError:
        raise AccountError("unknown role") from None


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

    def display_names(self, user_ids: Iterable[str]) -> dict[str, str]:
        """Names for showing people in one query; unknown ids are left out."""
        wanted = set(user_ids)
        if not wanted:
            return {}
        query = select(users.c.id, users.c.display_name).where(users.c.id.in_(wanted))
        with self._engine.connect() as c:
            return {r.id: r.display_name for r in c.execute(query)}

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


class AccountAdministration:
    """What an admin may do with accounts. The admin role grants no right over protocols."""

    def __init__(self, directory: SqlUserDirectory) -> None:
        self._directory = directory

    def all(self, admin_id: str) -> list[Account]:
        self._require_admin(admin_id)
        return self._directory.all()

    def create(
        self,
        admin_id: str,
        *,
        username: str,
        display_name: str,
        password: str,
        roles: Iterable[str],
    ) -> Account:
        self._require_admin(admin_id)
        return self._directory.create(
            username=username,
            display_name=display_name,
            password=password,
            roles=parse_roles(roles),
        )

    def change(
        self,
        admin_id: str,
        account_id: str,
        *,
        roles: Iterable[str] | None = None,
        active: bool | None = None,
        password: str | None = None,
    ) -> Account:
        self._require_admin(admin_id)
        parsed = parse_roles(roles) if roles is not None else None
        if account_id == admin_id and (
            active is False or (parsed is not None and UserRole.ADMIN not in parsed)
        ):
            raise SelfLockoutError("you cannot lock yourself out of account administration")
        return self._directory.change(account_id, roles=parsed, active=active, password=password)

    def _require_admin(self, admin_id: str) -> None:
        if not self._directory.get_actor(admin_id).has(UserRole.ADMIN):
            raise PermissionDeniedError("the admin role is needed")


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
