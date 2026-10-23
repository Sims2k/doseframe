"""`ProtocolVersion`, the aggregate root, and its lifecycle (State pattern).

A version is one complete, approvable set of protocol content. Its state decides which
operations are allowed; each state is its own class, so an approval step cannot be skipped by
accident. Content can only change while the version is a Draft. Every transition is recorded.

    Draft ⇄ InReview → Approved → Published → Superseded
                          └──────────┴────────────┴──→ Withdrawn
"""

from __future__ import annotations

from collections.abc import Callable, Collection
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from enum import StrEnum
from typing import ClassVar

from doseframe.findings import UNIT_ROLE, Finding, Severity
from doseframe.protocols.errors import (
    GuardFailedError,
    IllegalTransitionError,
    PermissionDeniedError,
)
from doseframe.protocols.limits import Limit, LimitTarget, WeightScope
from doseframe.protocols.model import Actor, UserRole
from doseframe.protocols.reference import CaseDirection, CaseResult, ReferenceCase
from doseframe.protocols.schemes import PreparationScheme, Workflow
from doseframe.protocols.single_dose import (
    SingleDoseSetup,
    deviation_limit_findings,
    syringe_findings,
)
from doseframe.units import Role, Unit, is_allowed, unit

# --- content -------------------------------------------------------------------------------


@dataclass(frozen=True, slots=True, kw_only=True)
class VersionContent:
    """Everything a reviewer approves. Immutable; a change produces a new content object."""

    weight_scope: WeightScope
    dose_unit: Unit
    scheme: PreparationScheme
    reference_cases: tuple[ReferenceCase, ...]
    review_due: date | None
    limits: tuple[Limit, ...] = ()
    rounding_policy_key: str = "none"
    device_profile_id: str | None = None
    notes: tuple[str, ...] = ()
    source: str = ""
    fictitious: bool = False
    usual_dose_units: tuple[Unit, ...] = ()
    max_rounding_deviation_pct: Decimal | None = None

    def evaluate_cases(self, setup: SingleDoseSetup | None = None) -> list[CaseResult]:
        return [self._evaluate_case(case, setup) for case in self.reference_cases]

    def _evaluate_case(self, case: ReferenceCase, setup: SingleDoseSetup | None) -> CaseResult:
        if case.weight.unit != unit("kg"):
            return CaseResult(case, None, passed=False, error="weight must be stored in kg")
        return case.evaluate(
            self.scheme, self.dose_unit, setup, self.limits, self.max_rounding_deviation_pct
        )

    def validate(
        self, rounding_keys: Collection[str], setup: SingleDoseSetup | None = None
    ) -> list[Finding]:
        """All findings about this content. Any BLOCK prevents submission and approval."""
        findings = list(self.scheme.validate())
        findings += self._validate_units()
        scope_findings = self._validate_scope()
        findings += scope_findings
        limit_findings = self._validate_limits()
        findings += limit_findings
        if not limit_findings:
            findings += self._validate_plausibility()
        findings += self._validate_cases(check_scope=not scope_findings, setup=setup)
        if self.scheme.workflow is Workflow.SINGLE_DOSE:
            findings += self._validate_single_dose(setup)
        if self.rounding_policy_key not in rounding_keys:
            findings.append(
                _block(
                    "unknown_rounding_policy",
                    f"rounding rule {self.rounding_policy_key!r} is not registered",
                    key=self.rounding_policy_key,
                )
            )
        if self.review_due is None:
            findings.append(
                _block("missing_field", "a review date is required", field="review_due")
            )
        return findings

    def _validate_units(self) -> list[Finding]:
        if not is_allowed(self.dose_unit, Role.DOSE):
            return [
                _block(
                    UNIT_ROLE,
                    f"{self.dose_unit.symbol} is not a dose unit",
                    field="dose_unit",
                    unit=self.dose_unit.symbol,
                )
            ]
        dose_dimension = self.dose_unit.terms[0][0].dimension
        for stock in self.scheme.stock_solutions:
            if stock.strength.unit.terms[0][0].dimension is not dose_dimension:
                return [
                    _block(
                        "dose_unit_does_not_match_stock",
                        f"dose in {self.dose_unit.symbol} does not fit {stock.label}",
                        stock=stock.label,
                    )
                ]
        return []

    def _validate_scope(self) -> list[Finding]:
        findings: list[Finding] = []
        bounds = [b for b in (self.weight_scope.lower, self.weight_scope.upper) if b is not None]
        for bound in bounds:
            if not is_allowed(bound.unit, Role.WEIGHT) or bound.value < 0:
                findings.append(_block("invalid_weight_scope", f"{bound} is not a weight bound"))
            elif bound.unit != unit("kg"):
                findings.append(_block("weight_unit_not_kg", f"{bound} must be stored in kg"))
        lower, upper = self.weight_scope.lower, self.weight_scope.upper
        if lower is None or upper is None:
            findings.append(_block("weight_scope_open", "the weight range needs both limits"))
        if not findings and lower is not None and upper is not None and lower >= upper:
            findings.append(
                _block("invalid_weight_scope", "the lower limit must be below the upper")
            )
        return findings

    def _validate_limits(self) -> list[Finding]:
        findings: list[Finding] = []
        expected = {
            LimitTarget.DOSE: self.dose_unit,
            LimitTarget.RATE: unit("ml/h"),
            LimitTarget.SETTING: unit("ml/h"),
            LimitTarget.WITHDRAWAL_VOLUME: unit("ml"),
        }
        for limit in self.limits:
            target = limit.target.value
            if not limit.justification.strip():
                findings.append(_block("limit_without_justification", "", target=target))
            if limit.severity is Severity.INFO:
                findings.append(_block("limit_severity", "a limit warns or blocks", target=target))
            bounds = [b for b in (limit.lower, limit.upper) if b is not None]
            if not bounds:
                findings.append(_block("limit_without_bound", "", target=target))
            if any(not b.unit.is_compatible(expected[limit.target]) for b in bounds):
                findings.append(_block("limit_unit_mismatch", "", target=target))
            elif limit.lower is not None and limit.upper is not None and limit.lower > limit.upper:
                findings.append(_block("limit_bounds_reversed", "", target=target))
        return findings

    def _validate_plausibility(self) -> list[Finding]:
        """V2-06: a two-sided usual range inside an upper hard limit, and fitting usual units."""
        findings: list[Finding] = []
        dose = [limit for limit in self.limits if limit.target is LimitTarget.DOSE]
        warn = [limit for limit in dose if limit.severity is Severity.WARN]
        hard = [limit for limit in dose if limit.severity is Severity.BLOCK]
        if len(warn) != 1 or warn[0].lower is None or warn[0].upper is None:
            findings.append(
                _block("usual_range_missing", "exactly one WARN dose limit with both bounds")
            )
        if not any(limit.upper is not None for limit in hard):
            findings.append(
                _block("dose_upper_block_missing", "a BLOCK dose limit with an upper bound")
            )
        if not findings:
            band = warn[0]
            for limit in hard:
                above = (
                    limit.upper is not None and band.upper is not None and band.upper > limit.upper
                )
                below = (
                    limit.lower is not None and band.lower is not None and band.lower < limit.lower
                )
                if above or below:
                    findings.append(
                        _block(
                            "usual_range_outside_limits",
                            "the usual range lies outside a hard limit",
                        )
                    )
        if len(self.usual_dose_units) > 3 or any(
            not u.is_compatible(self.dose_unit) for u in self.usual_dose_units
        ):
            findings.append(
                _block("usual_unit_invalid", "at most three usual units of the dose unit's kind")
            )
        return findings

    def _validate_single_dose(self, setup: SingleDoseSetup | None) -> list[Finding]:
        findings = deviation_limit_findings(self.max_rounding_deviation_pct)
        if setup is not None:
            findings += syringe_findings(setup.device)
        return findings

    def _validate_cases(self, *, check_scope: bool, setup: SingleDoseSetup | None) -> list[Finding]:
        if not self.reference_cases:
            return [_block("no_reference_case", "at least one reference case is required")]
        findings: list[Finding] = []
        for index, case in enumerate(self.reference_cases, start=1):
            if case.weight.unit != unit("kg"):
                findings.append(
                    _block(
                        "weight_unit_not_kg",
                        f"case {index}: weight must be stored in kg",
                        case=str(index),
                    )
                )
                continue
            if case.direction.workflow is not self.scheme.workflow:
                findings.append(
                    _block(
                        "reference_case_direction",
                        f"case {index}: direction does not fit this protocol",
                        case=str(index),
                    )
                )
                continue
            if (
                case.direction is CaseDirection.DAILY_DOSE_TO_ADMINISTRATION
                and case.expected_volume is None
            ):
                findings.append(
                    _block(
                        "reference_case_volume_missing",
                        f"case {index}: the expected volume is required",
                        case=str(index),
                    )
                )
                continue
            if not case.units_fit(self.dose_unit):
                findings.append(
                    _block("reference_case_units", f"case {index}: units", case=str(index))
                )
                continue
            if check_scope and not self.weight_scope.contains(case.weight):
                findings.append(
                    _block("reference_case_out_of_scope", f"case {index}", case=str(index))
                )
            result = self._evaluate_case(case, setup)
            if not result.passed:
                findings.append(
                    _block(
                        "reference_case_failed",
                        f"case {index}: expected {_expected(case)}, got {_got(result)}",
                        case=str(index),
                        expected=_expected(case),
                        computed=str(result.computed) if result.computed else "",
                        error=result.error or "",
                    )
                )
        return findings


# --- history -------------------------------------------------------------------------------


class EventKind(StrEnum):
    CREATED = "created"
    DERIVED = "derived"
    EDITED = "edited"
    SUBMITTED = "submitted"
    REJECTED = "rejected"
    APPROVED = "approved"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"
    WITHDRAWN = "withdrawn"


@dataclass(frozen=True, slots=True)
class LifecycleEvent:
    kind: EventKind
    at: datetime
    actor: str | None = None
    reason: str | None = None
    effective_from: date | None = None
    fallback_note: str | None = None


# --- states --------------------------------------------------------------------------------


class StateName(StrEnum):
    DRAFT = "draft"
    IN_REVIEW = "in_review"
    APPROVED = "approved"
    PUBLISHED = "published"
    SUPERSEDED = "superseded"
    WITHDRAWN = "withdrawn"


class Operation(StrEnum):
    """What a person can do with a version; reviewing means approving or rejecting."""

    EDIT = "edit"
    SUBMIT = "submit"
    REVIEW = "review"
    WITHDRAW = "withdraw"
    DERIVE = "derive"


class LifecycleState:
    """Base state: every operation is illegal unless a subclass allows it."""

    name: ClassVar[StateName]
    editable: ClassVar[bool] = False

    def allows(self, transition: str) -> bool:
        """True when this state overrides the base refusal for the transition."""
        return getattr(type(self), transition) is not getattr(LifecycleState, transition)

    def submit(self, v: ProtocolVersion) -> LifecycleState:
        raise self._illegal("submit")

    def reject(self, v: ProtocolVersion) -> LifecycleState:
        raise self._illegal("reject")

    def approve(self, v: ProtocolVersion) -> LifecycleState:
        raise self._illegal("approve")

    def publish(self, v: ProtocolVersion) -> LifecycleState:
        raise self._illegal("publish")

    def supersede(self, v: ProtocolVersion) -> LifecycleState:
        raise self._illegal("supersede")

    def withdraw(self, v: ProtocolVersion) -> LifecycleState:
        raise self._illegal("withdraw")

    def derive(self, v: ProtocolVersion) -> None:
        raise self._illegal("derive a draft from")

    def _illegal(self, operation: str) -> IllegalTransitionError:
        return IllegalTransitionError(f"cannot {operation} a version that is {self.name.value}")


class Draft(LifecycleState):
    name = StateName.DRAFT
    editable = True

    def submit(self, v: ProtocolVersion) -> LifecycleState:
        return InReview()


class InReview(LifecycleState):
    name = StateName.IN_REVIEW

    def reject(self, v: ProtocolVersion) -> LifecycleState:
        return Draft()

    def approve(self, v: ProtocolVersion) -> LifecycleState:
        return Approved()


class Approved(LifecycleState):
    name = StateName.APPROVED

    def publish(self, v: ProtocolVersion) -> LifecycleState:
        return Published()

    def supersede(self, v: ProtocolVersion) -> LifecycleState:
        """A newer version was published first; this one never comes into force."""
        return Superseded()

    def withdraw(self, v: ProtocolVersion) -> LifecycleState:
        return Withdrawn()


class Published(LifecycleState):
    name = StateName.PUBLISHED

    def supersede(self, v: ProtocolVersion) -> LifecycleState:
        return Superseded()

    def withdraw(self, v: ProtocolVersion) -> LifecycleState:
        return Withdrawn()

    def derive(self, v: ProtocolVersion) -> None:
        return None


class Superseded(LifecycleState):
    name = StateName.SUPERSEDED

    def withdraw(self, v: ProtocolVersion) -> LifecycleState:
        return Withdrawn()


class Withdrawn(LifecycleState):
    name = StateName.WITHDRAWN


_STATES: dict[StateName, type[LifecycleState]] = {
    cls.name: cls for cls in (Draft, InReview, Approved, Published, Superseded, Withdrawn)
}


# --- the aggregate root --------------------------------------------------------------------


class ProtocolVersion:
    """One version of a protocol. All changes go through its operations."""

    def __init__(
        self,
        *,
        id: str,
        protocol_id: str,
        number: int,
        author: str,
        content: VersionContent,
        based_on: str | None = None,
        change_reason: str = "",
        reviewer: str | None = None,
        effective_from: date | None = None,
        state: StateName = StateName.DRAFT,
        events: tuple[LifecycleEvent, ...] = (),
    ) -> None:
        self.id = id
        self.protocol_id = protocol_id
        self.number = number
        self.author = author
        self.based_on = based_on
        self._content = content
        self._change_reason = change_reason
        self._reviewer = reviewer
        self._effective_from = effective_from
        self._state: LifecycleState = _STATES[state]()
        self._events: list[LifecycleEvent] = list(events)

    # --- creation ---------------------------------------------------------------------------

    @classmethod
    def create_first_draft(
        cls, *, id: str, protocol_id: str, author: Actor, content: VersionContent, at: datetime
    ) -> ProtocolVersion:
        _require_role(author, UserRole.EDITOR, "create a protocol")
        return cls(
            id=id,
            protocol_id=protocol_id,
            number=1,
            author=author.user_id,
            content=content,
            events=(LifecycleEvent(EventKind.CREATED, at, author.user_id),),
        )

    def derive_draft(self, *, id: str, author: Actor, at: datetime) -> ProtocolVersion:
        """Prototype: copy this published version into a new Draft with the next number."""
        self._state.derive(self)
        _require_role(author, UserRole.EDITOR, "start a change")
        return ProtocolVersion(
            id=id,
            protocol_id=self.protocol_id,
            number=self.number + 1,
            author=author.user_id,
            content=self._content,
            based_on=self.id,
            events=(LifecycleEvent(EventKind.DERIVED, at, author.user_id, reason=self.id),),
        )

    # --- read access ------------------------------------------------------------------------

    @property
    def content(self) -> VersionContent:
        return self._content

    @property
    def state(self) -> StateName:
        return self._state.name

    @property
    def change_reason(self) -> str:
        return self._change_reason

    @property
    def reviewer(self) -> str | None:
        return self._reviewer

    @property
    def effective_from(self) -> date | None:
        return self._effective_from

    @property
    def events(self) -> tuple[LifecycleEvent, ...]:
        return tuple(self._events)

    def is_usable(self) -> bool:
        """Only a Published version reaches the calculator."""
        return self._state.name is StateName.PUBLISHED

    def is_review_overdue(self, today: date) -> bool:
        """Only a version in force can be overdue; a flag, not an expiry (DA-04)."""
        due = self._content.review_due
        return self.is_usable() and due is not None and due < today

    def permitted(self, actor: Actor) -> frozenset[Operation]:
        """What this person may do now. The operations themselves enforce the same rules."""
        checks = {
            Operation.EDIT: (self._state.editable, lambda: self._require_author(actor, "edit")),
            Operation.SUBMIT: (
                self._state.allows("submit"),
                lambda: self._require_author(actor, "submit"),
            ),
            Operation.REVIEW: (
                self._state.allows("approve"),
                lambda: self._require_reviewer(actor, "review"),
            ),
            Operation.WITHDRAW: (
                self._state.allows("withdraw"),
                lambda: _require_role(actor, UserRole.APPROVER, "withdraw a version"),
            ),
            Operation.DERIVE: (
                self._state.allows("derive"),
                lambda: _require_role(actor, UserRole.EDITOR, "start a change"),
            ),
        }
        return frozenset(
            op for op, (state_allows, check) in checks.items() if state_allows and _passes(check)
        )

    def last_event(self, kind: EventKind) -> LifecycleEvent | None:
        return next((e for e in reversed(self._events) if e.kind is kind), None)

    # --- transitions ------------------------------------------------------------------------

    def edit(
        self, actor: Actor, *, content: VersionContent, change_reason: str, at: datetime
    ) -> None:
        if not self._state.editable:
            raise IllegalTransitionError(f"cannot edit a version that is {self.state.value}")
        self._require_author(actor, "edit")
        self._content = content
        self._change_reason = change_reason
        self._record(EventKind.EDITED, at, actor.user_id)

    def submit(
        self,
        actor: Actor,
        *,
        at: datetime,
        rounding_keys: Collection[str],
        setup: SingleDoseSetup | None = None,
    ) -> None:
        self._require_author(actor, "submit")
        if self.based_on is not None and not self._change_reason.strip():
            raise GuardFailedError(
                "a reason for the change is required",
                [_block("missing_field", "change reason", field="change_reason")],
            )
        blocking = [f for f in self._content.validate(rounding_keys, setup) if f.blocks]
        if blocking:
            raise GuardFailedError("the version is not complete or not consistent", blocking)
        self._move(self._state.submit(self), EventKind.SUBMITTED, at, actor.user_id)

    def reject(self, reviewer: Actor, *, reason: str, at: datetime) -> None:
        self._require_reviewer(reviewer, "reject")
        if not reason.strip():
            raise GuardFailedError("a reason is required to reject")
        self._move(
            self._state.reject(self), EventKind.REJECTED, at, reviewer.user_id, reason=reason
        )

    def approve(
        self,
        reviewer: Actor,
        *,
        effective_from: date,
        today: date,
        at: datetime,
        rounding_keys: Collection[str],
        setup: SingleDoseSetup | None = None,
    ) -> None:
        """Guard G1: another person with the approver role, complete data, all cases pass."""
        next_state = self._state.approve(self)
        self._require_reviewer(reviewer, "approve")
        blocking = [f for f in self._content.validate(rounding_keys, setup) if f.blocks]
        if blocking:
            raise GuardFailedError("the version does not pass guard G1", blocking)
        if effective_from < today:
            raise GuardFailedError("the start date cannot be in the past")
        self._reviewer = reviewer.user_id
        self._effective_from = effective_from
        self._move(
            next_state, EventKind.APPROVED, at, reviewer.user_id, effective_from=effective_from
        )

    def publish(self, *, today: date, at: datetime) -> None:
        """Guard G2: the start date has been reached. Called by activation, not by a person."""
        next_state = self._state.publish(self)
        if self._effective_from is None or today < self._effective_from:
            raise GuardFailedError("the start date has not been reached")
        self._move(next_state, EventKind.PUBLISHED, at)

    def supersede(self, *, at: datetime) -> None:
        self._move(self._state.supersede(self), EventKind.SUPERSEDED, at)

    def withdraw(self, actor: Actor, *, reason: str, fallback_note: str, at: datetime) -> None:
        next_state = self._state.withdraw(self)
        _require_role(actor, UserRole.APPROVER, "withdraw a version")
        if not reason.strip():
            raise GuardFailedError("a reason is required to withdraw")
        self._move(
            next_state,
            EventKind.WITHDRAWN,
            at,
            actor.user_id,
            reason=reason,
            fallback_note=fallback_note.strip() or None,
        )

    # --- helpers ----------------------------------------------------------------------------

    def _move(
        self,
        state: LifecycleState,
        kind: EventKind,
        at: datetime,
        actor: str | None = None,
        *,
        reason: str | None = None,
        effective_from: date | None = None,
        fallback_note: str | None = None,
    ) -> None:
        self._state = state
        self._record(
            kind,
            at,
            actor,
            reason=reason,
            effective_from=effective_from,
            fallback_note=fallback_note,
        )

    def _record(
        self,
        kind: EventKind,
        at: datetime,
        actor: str | None,
        *,
        reason: str | None = None,
        effective_from: date | None = None,
        fallback_note: str | None = None,
    ) -> None:
        self._events.append(LifecycleEvent(kind, at, actor, reason, effective_from, fallback_note))

    def _require_author(self, actor: Actor, action: str) -> None:
        if actor.user_id != self.author:
            raise PermissionDeniedError(f"only the author may {action} this draft")

    def _require_reviewer(self, reviewer: Actor, action: str) -> None:
        if reviewer.user_id == self.author:
            raise PermissionDeniedError(f"the author cannot {action} their own change")
        _require_role(reviewer, UserRole.APPROVER, action)

    def __repr__(self) -> str:
        return f"<ProtocolVersion {self.id} #{self.number} {self.state.value}>"


def _require_role(actor: Actor, role: UserRole, action: str) -> None:
    if not actor.has(role):
        raise PermissionDeniedError(f"the {role.value} role is needed to {action}")


def _passes(check: Callable[[], None]) -> bool:
    try:
        check()
    except PermissionDeniedError:
        return False
    return True


def _expected(case: ReferenceCase) -> str:
    if case.expected_volume is None:
        return str(case.expected)
    return f"{case.expected} / {case.expected_volume}"


def _got(result: CaseResult) -> str:
    return f"{result.computed}" + (f" ({result.error})" if result.error else "")


def _block(code: str, message: str, **params: str) -> Finding:
    return Finding(code, Severity.BLOCK, message or code, params)
