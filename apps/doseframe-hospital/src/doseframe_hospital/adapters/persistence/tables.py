"""The database schema: protocol content and accounts only, never case data."""

from __future__ import annotations

from datetime import UTC, datetime

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Dialect,
    ForeignKey,
    Integer,
    MetaData,
    String,
    Table,
    Text,
    TypeDecorator,
    UniqueConstraint,
)


class UtcDateTime(TypeDecorator[datetime]):
    """Timestamps stored in UTC and read back with their time zone (SQLite drops it)."""

    impl = DateTime
    cache_ok = True

    def process_bind_param(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        if value is None:
            return None
        if value.tzinfo is None:
            raise ValueError("timestamps must carry a time zone")
        return value.astimezone(UTC).replace(tzinfo=None)

    def process_result_value(self, value: datetime | None, dialect: Dialect) -> datetime | None:
        return value.replace(tzinfo=UTC) if value is not None else None


metadata = MetaData()

app_meta = Table(
    "app_meta",
    metadata,
    Column("key", String, primary_key=True),
    Column("value", String, nullable=False),
)

medications = Table(
    "medications",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("active_ingredient", String, nullable=False),
    Column("trade_names", JSON, nullable=False),
)

protocols = Table(
    "protocols",
    metadata,
    Column("id", String, primary_key=True),
    Column("medication_id", String, ForeignKey("medications.id"), nullable=False),
    Column("name", String, nullable=False),
)

protocol_versions = Table(
    "protocol_versions",
    metadata,
    Column("id", String, primary_key=True),
    Column("protocol_id", String, ForeignKey("protocols.id"), nullable=False, index=True),
    Column("number", Integer, nullable=False),
    Column("state", String, nullable=False, index=True),
    Column("author", String, nullable=False),
    Column("reviewer", String),
    Column("based_on", String),
    Column("change_reason", Text, nullable=False),
    Column("effective_from", Date, index=True),
    Column("review_due", Date, index=True),
    Column("content", JSON, nullable=False),
    # Optimistic locking: a save only succeeds on the revision that was read.
    Column("revision", Integer, nullable=False, default=1),
    UniqueConstraint("protocol_id", "number"),
)

lifecycle_events = Table(
    "lifecycle_events",
    metadata,
    Column("version_id", String, ForeignKey("protocol_versions.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("kind", String, nullable=False),
    Column("at", UtcDateTime(), nullable=False),
    Column("actor", String),
    Column("reason", Text),
    Column("effective_from", Date),
    Column("fallback_note", Text),
)

device_profiles = Table(
    "device_profiles",
    metadata,
    Column("id", String, primary_key=True),
    Column("name", String, nullable=False),
    Column("content", JSON, nullable=False),
)

# Every saved state of a device profile, with who saved it and when.
device_profile_changes = Table(
    "device_profile_changes",
    metadata,
    Column("profile_id", String, ForeignKey("device_profiles.id"), primary_key=True),
    Column("seq", Integer, primary_key=True),
    Column("at", UtcDateTime(), nullable=False),
    Column("actor", String, nullable=False),
    Column("content", JSON, nullable=False),
)

users = Table(
    "users",
    metadata,
    Column("id", String, primary_key=True),
    Column("username", String, nullable=False, unique=True),
    Column("display_name", String, nullable=False),
    Column("password_hash", String, nullable=False),
    Column("roles", JSON, nullable=False),
    Column("active", Boolean, nullable=False),
)
