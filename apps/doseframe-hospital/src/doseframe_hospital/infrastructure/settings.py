"""Configuration from environment variables. Hospital facts live here or in protocol data."""

from __future__ import annotations

import logging
import os
import secrets
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

DEFAULT_FALLBACK = (
    "Use the approved paper table and ask the doctor on duty. Doseframe gives no numbers now."
)


@dataclass(frozen=True, slots=True)
class Settings:
    database_url: str = "sqlite:///./doseframe.sqlite3"
    secret_key: str = field(default_factory=lambda: secrets.token_urlsafe(32))
    ward_access_token: str | None = None
    default_fallback: str = DEFAULT_FALLBACK
    session_idle_minutes: int = 30
    cors_origins: tuple[str, ...] = ("http://localhost:3000",)
    secure_cookies: bool = False
    timezone: str = "Europe/Berlin"
    disposable_database: bool = False
    seed_dev_accounts: bool = True
    seed_on_start: bool = False

    @classmethod
    def from_env(cls, env: dict[str, str] | None = None) -> Settings:
        e = os.environ if env is None else env
        defaults = cls()
        origins = e.get("DOSEFRAME_CORS_ORIGINS")
        if "DOSEFRAME_SECRET_KEY" not in e:
            logging.getLogger("doseframe_hospital").warning(
                "DOSEFRAME_SECRET_KEY is not set: a random key is used, so a restart ends "
                "every session and ward unlock"
            )
        return cls(
            database_url=e.get("DOSEFRAME_DATABASE_URL", defaults.database_url),
            secret_key=e.get("DOSEFRAME_SECRET_KEY", defaults.secret_key),
            ward_access_token=e.get("DOSEFRAME_WARD_ACCESS_TOKEN") or None,
            default_fallback=e.get("DOSEFRAME_FALLBACK", defaults.default_fallback),
            session_idle_minutes=int(
                e.get("DOSEFRAME_SESSION_IDLE_MINUTES", defaults.session_idle_minutes)
            ),
            cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip())
            if origins
            else defaults.cors_origins,
            secure_cookies=e.get("DOSEFRAME_SECURE_COOKIES", "false").lower() == "true",
            timezone=e.get("DOSEFRAME_TIMEZONE", defaults.timezone),
            disposable_database=e.get("DOSEFRAME_DISPOSABLE_DATABASE", "false").lower() == "true",
            seed_dev_accounts=e.get("DOSEFRAME_SEED_DEV_ACCOUNTS", "true").lower() == "true",
            seed_on_start=e.get("DOSEFRAME_SEED_ON_START", "false").lower() == "true",
        )


class SystemClock:
    """Today in the hospital's time zone, so a start date begins at local midnight."""

    def __init__(self, timezone: str) -> None:
        self._zone = ZoneInfo(timezone)

    def today(self) -> date:
        return datetime.now(self._zone).date()

    def now(self) -> datetime:
        return datetime.now(UTC)
