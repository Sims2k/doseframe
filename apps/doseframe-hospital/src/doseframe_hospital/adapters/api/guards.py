"""Two in-memory guards for the sign-in: a limit on failed attempts, and the list of live sessions.

The session cookie is signed, not stored, so a copied cookie would outlive a logout. The registry
closes that gap: a session counts only while its id is registered here. A restart therefore signs
everyone out, which a ward tool can accept.
"""

# ponytail: per-process memory; both move to the database once more than one worker runs.

from __future__ import annotations

import secrets
import time
from collections.abc import Callable

from doseframe_hospital.adapters.api.errors import ApiError


class AttemptLimiter:
    """At most `limit` failed attempts per key (scope and client address) within `window_s`."""

    def __init__(
        self, limit: int = 5, window_s: float = 900, now: Callable[[], float] = time.monotonic
    ) -> None:
        self._limit = limit
        self._window = window_s
        self._now = now
        self._failures: dict[str, list[float]] = {}

    def check(self, key: str) -> None:
        cutoff = self._now() - self._window
        recent = [t for t in self._failures.get(key, []) if t > cutoff]
        self._failures[key] = recent
        if len(recent) >= self._limit:
            raise ApiError(429, "too_many_attempts", "too many failed attempts, try again later")

    def fail(self, key: str) -> None:
        self._failures.setdefault(key, []).append(self._now())

    def clear(self, key: str) -> None:
        self._failures.pop(key, None)


class SessionRegistry:
    """Session ids that are currently signed in, mapped to their user id."""

    def __init__(self) -> None:
        self._live: dict[str, str] = {}

    def open(self, user_id: str) -> str:
        session_id = secrets.token_urlsafe(24)
        self._live[session_id] = user_id
        return session_id

    def close(self, session_id: object) -> None:
        if isinstance(session_id, str):
            self._live.pop(session_id, None)

    def is_live(self, session_id: object, user_id: str) -> bool:
        return isinstance(session_id, str) and self._live.get(session_id) == user_id
