"""Activation: an approved version comes into force on its start date (decision D-07).

There is no background job. Every read path runs activation first, so the state is correct
whenever anyone looks.
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import date, datetime

from doseframe.protocols.version import ProtocolVersion, StateName


def activate_due(
    versions: Iterable[ProtocolVersion], *, today: date, at: datetime
) -> list[ProtocolVersion]:
    """Publish the newest approved version whose start date has come; return what changed.

    The newest such version wins. The previously published version and every older approved
    version are superseded, so an older approval with a later date can never come back.
    """
    all_versions = list(versions)
    due = [
        v
        for v in all_versions
        if v.state is StateName.APPROVED
        and v.effective_from is not None
        and v.effective_from <= today
    ]
    if not due:
        return []
    winner = max(due, key=lambda v: v.number)
    published = [v for v in all_versions if v.state is StateName.PUBLISHED]
    if any(p.number > winner.number for p in published):
        return []
    changed: list[ProtocolVersion] = []
    for version in published:
        version.supersede(at=at)
        changed.append(version)
    winner.publish(today=today, at=at)
    changed.append(winner)
    for version in all_versions:
        if version.state is StateName.APPROVED and version.number < winner.number:
            version.supersede(at=at)
            changed.append(version)
    return changed


def _due(version: ProtocolVersion, today: date) -> bool:
    return version.effective_from is not None and version.effective_from <= today
