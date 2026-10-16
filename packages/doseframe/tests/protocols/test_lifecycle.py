"""The protocol lifecycle (spec Section 7.2): states, guards, four-eyes rule, history."""

from __future__ import annotations

from dataclasses import replace
from datetime import date, timedelta

import pytest
from support import (
    ADMIN,
    APPROVER,
    APPROVING_EDITOR,
    EDITOR,
    EDITOR_2,
    NOW,
    ROUNDING_KEYS,
    TODAY,
    adrenaline_content,
    q,
)

from doseframe.protocols import (
    Actor,
    EventKind,
    GuardFailedError,
    IllegalTransitionError,
    Operation,
    PermissionDeniedError,
    ProtocolVersion,
    StateName,
    UserRole,
    WeightScope,
)


def draft(author: Actor = EDITOR) -> ProtocolVersion:
    return ProtocolVersion.create_first_draft(
        id="v1", protocol_id="p1", author=author, content=adrenaline_content(), at=NOW
    )


def in_review() -> ProtocolVersion:
    version = draft()
    version.submit(EDITOR, at=NOW, rounding_keys=ROUNDING_KEYS)
    return version


def approved(effective_from: date = TODAY) -> ProtocolVersion:
    version = in_review()
    version.approve(
        APPROVER, effective_from=effective_from, today=TODAY, at=NOW, rounding_keys=ROUNDING_KEYS
    )
    return version


def published() -> ProtocolVersion:
    version = approved()
    version.publish(today=TODAY, at=NOW)
    return version


class TestHappyPath:
    def test_full_life(self) -> None:
        version = published()
        assert version.state is StateName.PUBLISHED
        assert version.is_usable()
        assert version.reviewer == "anna"
        assert version.effective_from == TODAY
        assert [e.kind for e in version.events] == [
            EventKind.CREATED,
            EventKind.SUBMITTED,
            EventKind.APPROVED,
            EventKind.PUBLISHED,
        ]
        assert version.events[2].effective_from == TODAY

    def test_only_published_is_usable(self) -> None:
        assert not draft().is_usable()
        assert not in_review().is_usable()
        assert not approved().is_usable()

    def test_reject_returns_to_draft_with_reason(self) -> None:
        version = in_review()
        version.reject(APPROVER, reason="add a case at the warning limit", at=NOW)
        assert version.state is StateName.DRAFT
        rejected = version.last_event(EventKind.REJECTED)
        assert rejected is not None
        assert rejected.reason == "add a case at the warning limit"
        version.submit(EDITOR, at=NOW, rounding_keys=ROUNDING_KEYS)
        assert version.state is StateName.IN_REVIEW


class TestFourEyes:
    def test_author_cannot_approve_own_change(self) -> None:
        """Even an author who holds the approver role (spec Section 3)."""
        version = draft(APPROVING_EDITOR)
        version.submit(APPROVING_EDITOR, at=NOW, rounding_keys=ROUNDING_KEYS)
        with pytest.raises(PermissionDeniedError):
            version.approve(
                APPROVING_EDITOR,
                effective_from=TODAY,
                today=TODAY,
                at=NOW,
                rounding_keys=ROUNDING_KEYS,
            )
        with pytest.raises(PermissionDeniedError):
            version.reject(APPROVING_EDITOR, reason="x", at=NOW)

    @pytest.mark.parametrize("actor", [EDITOR_2, ADMIN])
    def test_without_approver_role(self, actor: Actor) -> None:
        """AT-12: a restricted role cannot approve or withdraw."""
        version = in_review()
        with pytest.raises(PermissionDeniedError):
            version.approve(
                actor, effective_from=TODAY, today=TODAY, at=NOW, rounding_keys=ROUNDING_KEYS
            )
        live = published()
        with pytest.raises(PermissionDeniedError):
            live.withdraw(actor, reason="x", fallback_note="paper", at=NOW)

    def test_admin_cannot_create_content(self) -> None:
        with pytest.raises(PermissionDeniedError):
            draft(ADMIN)

    def test_only_the_author_edits_and_submits(self) -> None:
        version = draft()
        with pytest.raises(PermissionDeniedError):
            version.edit(EDITOR_2, content=adrenaline_content(), change_reason="x", at=NOW)
        with pytest.raises(PermissionDeniedError):
            version.submit(EDITOR_2, at=NOW, rounding_keys=ROUNDING_KEYS)


class TestGuards:
    def test_g1_blocks_failing_reference_cases(self) -> None:
        """A changed concentration that no longer gives the worked example is not approvable."""
        version = draft()
        scheme = replace(adrenaline_content().scheme, drug_amount=q("15", "mg"))
        version.edit(EDITOR, content=adrenaline_content(scheme=scheme), change_reason="", at=NOW)
        with pytest.raises(GuardFailedError) as err:
            version.submit(EDITOR, at=NOW, rounding_keys=ROUNDING_KEYS)
        assert {f.code for f in err.value.findings} == {"reference_case_failed"}

    def test_g1_unknown_rounding_rule(self) -> None:
        version = in_review()
        with pytest.raises(GuardFailedError) as err:
            version.approve(
                APPROVER, effective_from=TODAY, today=TODAY, at=NOW, rounding_keys={"other"}
            )
        assert [f.code for f in err.value.findings] == ["unknown_rounding_policy"]
        assert version.state is StateName.IN_REVIEW

    def test_start_date_in_the_past(self) -> None:
        with pytest.raises(GuardFailedError):
            approved(effective_from=TODAY - timedelta(days=1))

    def test_g2_start_date_not_reached(self) -> None:
        version = approved(effective_from=TODAY + timedelta(days=3))
        with pytest.raises(GuardFailedError):
            version.publish(today=TODAY, at=NOW)
        version.publish(today=TODAY + timedelta(days=3), at=NOW)
        assert version.is_usable()

    def test_derived_draft_needs_a_reason(self) -> None:
        child = published().derive_draft(id="v2", author=EDITOR_2, at=NOW)
        with pytest.raises(GuardFailedError):
            child.submit(EDITOR_2, at=NOW, rounding_keys=ROUNDING_KEYS)
        child.edit(EDITOR_2, content=child.content, change_reason="new range", at=NOW)
        child.submit(EDITOR_2, at=NOW, rounding_keys=ROUNDING_KEYS)
        assert child.state is StateName.IN_REVIEW

    @pytest.mark.parametrize("reason", ["", "  "])
    def test_reasons_are_required(self, reason: str) -> None:
        with pytest.raises(GuardFailedError):
            in_review().reject(APPROVER, reason=reason, at=NOW)
        with pytest.raises(GuardFailedError):
            published().withdraw(APPROVER, reason=reason, fallback_note="paper", at=NOW)


class TestIllegalTransitions:
    def test_cannot_skip_review(self) -> None:
        with pytest.raises(IllegalTransitionError):
            draft().approve(
                APPROVER, effective_from=TODAY, today=TODAY, at=NOW, rounding_keys=ROUNDING_KEYS
            )
        with pytest.raises(IllegalTransitionError):
            draft().publish(today=TODAY, at=NOW)
        with pytest.raises(IllegalTransitionError):
            in_review().publish(today=TODAY, at=NOW)

    def test_content_is_frozen_after_submission(self) -> None:
        for version in (in_review(), approved(), published()):
            with pytest.raises(IllegalTransitionError):
                version.edit(EDITOR, content=adrenaline_content(), change_reason="x", at=NOW)

    def test_withdrawn_is_final(self) -> None:
        version = published()
        version.withdraw(APPROVER, reason="error found", fallback_note="paper table", at=NOW)
        assert version.state is StateName.WITHDRAWN
        assert not version.is_usable()
        withdrawn = version.last_event(EventKind.WITHDRAWN)
        assert withdrawn is not None
        assert withdrawn.fallback_note == "paper table"
        with pytest.raises(IllegalTransitionError):
            version.withdraw(APPROVER, reason="again", fallback_note="", at=NOW)
        with pytest.raises(IllegalTransitionError):
            version.derive_draft(id="v2", author=EDITOR, at=NOW)
        with pytest.raises(IllegalTransitionError):
            version.supersede(at=NOW)

    def test_drafts_cannot_be_withdrawn_or_superseded(self) -> None:
        with pytest.raises(IllegalTransitionError):
            draft().withdraw(APPROVER, reason="x", fallback_note="", at=NOW)
        with pytest.raises(IllegalTransitionError):
            in_review().supersede(at=NOW)
        with pytest.raises(IllegalTransitionError):
            draft().reject(APPROVER, reason="x", at=NOW)
        with pytest.raises(IllegalTransitionError):
            approved().submit(EDITOR, at=NOW, rounding_keys=ROUNDING_KEYS)

    def test_withdraw_from_approved_and_superseded(self) -> None:
        version = approved()
        version.withdraw(APPROVER, reason="x", fallback_note=" ", at=NOW)
        assert version.state is StateName.WITHDRAWN
        withdrawn = version.last_event(EventKind.WITHDRAWN)
        assert withdrawn is not None
        assert withdrawn.fallback_note is None
        old = published()
        old.supersede(at=NOW)
        old.withdraw(APPROVER, reason="x", fallback_note="", at=NOW)
        assert old.state is StateName.WITHDRAWN


class TestDerive:
    def test_prototype_copies_content_and_links_the_base(self) -> None:
        base = published()
        child = base.derive_draft(id="v2", author=EDITOR_2, at=NOW)
        assert child.number == 2
        assert child.based_on == "v1"
        assert child.content == base.content
        assert child.author == "ed"
        assert child.state is StateName.DRAFT
        assert child.events[0].kind is EventKind.DERIVED

    def test_editing_the_copy_never_changes_the_base(self) -> None:
        base = published()
        child = base.derive_draft(id="v2", author=EDITOR, at=NOW)
        new_scope = WeightScope(q("0.3", "kg"), q("12", "kg"))
        child.edit(
            EDITOR,
            content=adrenaline_content(weight_scope=new_scope),
            change_reason="range",
            at=NOW,
        )
        assert base.content.weight_scope.upper == q("10", "kg")
        assert child.content.weight_scope.upper == q("12", "kg")

    def test_only_from_published(self) -> None:
        with pytest.raises(IllegalTransitionError):
            draft().derive_draft(id="v2", author=EDITOR, at=NOW)

    def test_derive_needs_editor_role(self) -> None:
        with pytest.raises(PermissionDeniedError):
            published().derive_draft(id="v2", author=APPROVER, at=NOW)


def test_review_overdue_flag() -> None:
    version = published()
    assert not version.is_review_overdue(date(2027, 10, 1))
    assert version.is_review_overdue(date(2027, 10, 2))
    no_date = ProtocolVersion(
        id="x",
        protocol_id="p",
        number=1,
        author="eve",
        content=adrenaline_content(review_due=None),
    )
    assert not no_date.is_review_overdue(TODAY)
    assert repr(no_date) == "<ProtocolVersion x #1 draft>"


def test_review_overdue_only_when_in_force() -> None:
    assert not draft().is_review_overdue(date(2027, 10, 2))


class TestPermitted:
    """What the office offers matches what the operations allow."""

    def test_draft(self) -> None:
        assert draft().permitted(EDITOR) == {Operation.EDIT, Operation.SUBMIT}
        assert draft().permitted(EDITOR_2) == frozenset()
        assert draft().permitted(APPROVER) == frozenset()

    def test_in_review(self) -> None:
        assert in_review().permitted(APPROVER) == {Operation.REVIEW}
        assert in_review().permitted(APPROVING_EDITOR) == frozenset()  # the author (G1)
        assert in_review().permitted(ADMIN) == frozenset()

    def test_published(self) -> None:
        assert published().permitted(APPROVER) == {Operation.WITHDRAW}
        assert published().permitted(EDITOR_2) == {Operation.DERIVE}
        assert published().permitted(APPROVING_EDITOR) == {Operation.WITHDRAW, Operation.DERIVE}

    def test_approved_can_only_be_withdrawn(self) -> None:
        assert approved(TODAY + timedelta(days=3)).permitted(APPROVER) == {Operation.WITHDRAW}


def test_actor_roles() -> None:
    assert APPROVER.has(UserRole.APPROVER)
    assert not APPROVER.has(UserRole.EDITOR)
