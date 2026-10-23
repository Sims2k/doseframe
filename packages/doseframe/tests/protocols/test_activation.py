"""Activation on the start date (decision D-07, spec Section 7.3) and the review diff."""

from __future__ import annotations

from datetime import date, timedelta

from support import APPROVER, EDITOR, NOW, ROUNDING_KEYS, TODAY, adrenaline_content, q

from doseframe.protocols import (
    ProtocolVersion,
    StateName,
    WeightScope,
    activate_due,
    diff_contents,
    flatten,
)


def approved(number: int, effective_from: date) -> ProtocolVersion:
    version = ProtocolVersion(
        id=f"v{number}",
        protocol_id="p1",
        number=number,
        author="eve",
        content=adrenaline_content(),
        state=StateName.IN_REVIEW,
    )
    version.approve(
        APPROVER, effective_from=effective_from, today=TODAY, at=NOW, rounding_keys=ROUNDING_KEYS
    )
    return version


def test_nothing_due() -> None:
    later = approved(1, TODAY + timedelta(days=1))
    assert activate_due([later], today=TODAY, at=NOW) == []
    assert later.state is StateName.APPROVED


def test_first_version_comes_into_force() -> None:
    v1 = approved(1, TODAY)
    assert activate_due([v1], today=TODAY, at=NOW) == [v1]
    assert v1.state is StateName.PUBLISHED


def test_new_version_supersedes_the_old_one_on_its_date() -> None:
    v7 = approved(7, TODAY)
    activate_due([v7], today=TODAY, at=NOW)
    v8 = approved(8, TODAY + timedelta(days=2))
    assert activate_due([v7, v8], today=TODAY + timedelta(days=1), at=NOW) == []
    assert v7.is_usable()
    changed = activate_due([v7, v8], today=TODAY + timedelta(days=2), at=NOW)
    assert changed == [v7, v8]
    assert v7.state is StateName.SUPERSEDED
    assert v8.state is StateName.PUBLISHED


def test_an_older_approval_can_never_come_back() -> None:
    v8 = approved(8, TODAY + timedelta(days=5))
    v9 = approved(9, TODAY)
    activate_due([v8, v9], today=TODAY, at=NOW)
    assert v9.state is StateName.PUBLISHED
    assert v8.state is StateName.SUPERSEDED
    assert activate_due([v8, v9], today=TODAY + timedelta(days=5), at=NOW) == []
    assert v9.is_usable()


def test_older_approved_never_overrides_newer_published() -> None:
    v9 = approved(9, TODAY)
    activate_due([v9], today=TODAY, at=NOW)
    stale = ProtocolVersion(
        id="v8",
        protocol_id="p1",
        number=8,
        author="eve",
        content=adrenaline_content(),
        state=StateName.APPROVED,
        effective_from=TODAY,
    )
    assert activate_due([stale, v9], today=TODAY, at=NOW) == []


def test_withdrawn_published_is_not_revived() -> None:
    """DA-03: withdrawing the published version leaves no usable version."""
    v1 = approved(1, TODAY)
    activate_due([v1], today=TODAY, at=NOW)
    v2 = approved(2, TODAY)
    activate_due([v1, v2], today=TODAY, at=NOW)
    v2.withdraw(APPROVER, reason="error", fallback_note="paper table", at=NOW)
    activate_due([v1, v2], today=TODAY, at=NOW)
    assert not any(v.is_usable() for v in (v1, v2))


def test_diff_shows_only_changes() -> None:
    before = adrenaline_content()
    after = adrenaline_content(weight_scope=WeightScope(q("0.3", "kg"), q("12", "kg")), notes=())
    changes = {c.path: (c.before, c.after) for c in diff_contents(before, after)}
    assert changes == {
        "weight_scope.upper": ("10 kg", "12 kg"),
        "notes[1]": ("Carrier solution runs in parallel (fictitious note)", None),
        "notes": (None, "—"),
    }


def test_diff_against_nothing_lists_everything() -> None:
    changes = diff_contents(None, adrenaline_content())
    paths = [c.path for c in changes]
    assert "scheme.kind" in paths
    assert "dose_unit" in paths
    assert all(c.before is None for c in changes)


def test_flatten() -> None:
    flat = flatten(adrenaline_content())
    assert flat["scheme.kind"] == "standard_concentration"
    assert flat["scheme.final_volume"] == "50 ml"
    assert flat["dose_unit"] == "µg/kg/min"
    assert flat["weight_scope.lower"] == "0.3 kg"
    assert flat["review_due"] == "2027-10-01"
    assert flat["limits[1].severity"] == "2"
    assert flat["fictitious"] == "True"
    assert flat["rounding_policy_key"] == "none"
    assert flatten(object(), "x")["x"].startswith("<object")
    assert flatten(EDITOR.roles, "roles")["roles"]
