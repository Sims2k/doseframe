"""The protocol office: create, change, review, approve and withdraw protocol versions.

Every action resolves the person's roles through the user directory; it never trusts roles a
client claims. The domain enforces the four-eyes rule a second time.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date

from doseframe.findings import Finding, Severity
from doseframe.protocols import (
    Actor,
    CaseResult,
    DeviceProfile,
    DeviceProfileChange,
    FieldChange,
    GovernanceError,
    GuardFailedError,
    Medication,
    Operation,
    PermissionDeniedError,
    Protocol,
    ProtocolTitle,
    ProtocolVersion,
    SingleDoseSetup,
    StateName,
    UserRole,
    VersionContent,
    diff_contents,
    title_of,
)
from doseframe.rounding import RoundingPolicyRegistry
from doseframe.use_cases.gate import activate
from doseframe.use_cases.ports import Clock, NotFoundError, ProtocolRepository, UserDirectory

OPEN_STATES = frozenset({StateName.DRAFT, StateName.IN_REVIEW, StateName.APPROVED})
EVER_APPROVED = frozenset(
    {StateName.APPROVED, StateName.PUBLISHED, StateName.SUPERSEDED, StateName.WITHDRAWN}
)
IDENTITY_CHANGED = "protocol_identity_changed"
_IDENTITY_PARTS = ("strength", "carrier", "syringe", "weight")


class OpenChangeExistsError(GovernanceError):
    """A protocol has at most one change in progress (Draft, InReview or a scheduled approval)."""


@dataclass(frozen=True, slots=True)
class Evaluation:
    """The live check while editing: validation findings and every reference case."""

    findings: tuple[Finding, ...]
    cases: tuple[CaseResult, ...]

    @property
    def submittable(self) -> bool:
        return not any(f.blocks for f in self.findings)


@dataclass(frozen=True, slots=True)
class VersionOverview:
    version_id: str
    number: int
    state: StateName
    author: str
    reviewer: str | None
    effective_from: date | None
    review_due: date | None
    review_overdue: bool
    fictitious: bool


@dataclass(frozen=True, slots=True)
class ProtocolOverview:
    protocol: Protocol
    medication: Medication
    versions: tuple[VersionOverview, ...]
    title: ProtocolTitle

    @property
    def published(self) -> VersionOverview | None:
        return next((v for v in self.versions if v.state is StateName.PUBLISHED), None)


@dataclass(frozen=True, slots=True)
class ApprovalReasons:
    """Why an approver may approve (guard G1), shown next to the approve button."""

    not_author: bool
    approver_role: bool
    complete: bool
    cases_pass: bool


@dataclass(frozen=True, slots=True)
class VersionDetail:
    """One version as the office shows it: content, live check, and what the reader may do."""

    version: ProtocolVersion
    protocol: Protocol
    medication: Medication
    evaluation: Evaluation
    permitted: frozenset[Operation]
    approval: ApprovalReasons
    review_overdue: bool
    today: date  # the hospital's date: the earliest start date an approval accepts
    title: ProtocolTitle


class ProtocolOffice:
    """All governance interactors share these collaborators; each method is one use case."""

    def __init__(
        self,
        repo: ProtocolRepository,
        users: UserDirectory,
        clock: Clock,
        registry: RoundingPolicyRegistry,
    ) -> None:
        self._repo = repo
        self._users = users
        self._clock = clock
        self._registry = registry

    # --- reading ----------------------------------------------------------------------------

    def list_protocols(self, user_id: str) -> list[ProtocolOverview]:
        self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        today = self._clock.today()
        overviews: list[ProtocolOverview] = []
        with self._repo.transaction():
            for protocol in self._repo.list_protocols():
                versions = activate(self._repo, protocol.id, self._clock)
                medication = self._repo.get_medication(protocol.medication_id)
                ordered = sorted(versions, key=lambda v: v.number)
                rows = tuple(_overview(v, today) for v in ordered)
                shown = next((v for v in ordered if v.state is StateName.PUBLISHED), ordered[-1])
                title = self._title(protocol, medication, shown.content)
                overviews.append(ProtocolOverview(protocol, medication, rows, title))
        return sorted(overviews, key=lambda o: (o.medication.name, o.title.text()))

    def get_version(self, user_id: str, version_id: str) -> ProtocolVersion:
        self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        with self._repo.transaction():
            version = self._repo.get_version(version_id)
            activate(self._repo, version.protocol_id, self._clock)
            return self._repo.get_version(version_id)

    def version_detail(self, user_id: str, version_id: str) -> VersionDetail:
        actor = self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        with self._repo.transaction():
            protocol_id = self._repo.get_version(version_id).protocol_id
            versions = activate(self._repo, protocol_id, self._clock)
            version = self._repo.get_version(version_id)
            protocol = self._repo.get_protocol(protocol_id)
            medication = self._repo.get_medication(protocol.medication_id)
            title = self._title(protocol, medication, version.content)
        evaluation = self._evaluate(version.content, protocol_id)
        permitted = version.permitted(actor)
        if any(v.state in OPEN_STATES for v in versions):
            permitted -= {Operation.DERIVE}  # one change at a time (derive_draft refuses it)
        approval = ApprovalReasons(
            not_author=actor.user_id != version.author,
            approver_role=actor.has(UserRole.APPROVER),
            complete=evaluation.submittable,
            cases_pass=bool(evaluation.cases) and all(c.passed for c in evaluation.cases),
        )
        return VersionDetail(
            version=version,
            protocol=protocol,
            medication=medication,
            evaluation=evaluation,
            permitted=permitted,
            approval=approval,
            review_overdue=version.is_review_overdue(self._clock.today()),
            today=self._clock.today(),
            title=title,
        )

    def diff(self, user_id: str, version_id: str) -> list[FieldChange]:
        """The version against the one it is based on; everything for a first version."""
        version = self.get_version(user_id, version_id)
        base = self._repo.get_version(version.based_on) if version.based_on else None
        return diff_contents(base.content if base else None, version.content)

    def evaluate(
        self, user_id: str, content: VersionContent, protocol_id: str | None = None
    ) -> Evaluation:
        """Validation and reference cases for content being edited; changes nothing.

        With the protocol it belongs to, a change to a name-defining part is reported too.
        """
        self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        return self._evaluate(content, protocol_id)

    def list_medications(self, user_id: str) -> list[Medication]:
        self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        return self._repo.list_medications()

    def list_device_profiles(self, user_id: str) -> list[DeviceProfile]:
        self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        return self._repo.list_device_profiles()

    # --- content ----------------------------------------------------------------------------

    def create_medication(
        self, user_id: str, *, name: str, active_ingredient: str, trade_names: tuple[str, ...] = ()
    ) -> Medication:
        self._actor(user_id, UserRole.EDITOR)
        if not name.strip() or not active_ingredient.strip():
            raise GovernanceError("a medication needs a name and an active ingredient")
        medication = Medication(
            self._repo.new_id(), name.strip(), active_ingredient.strip(), trade_names
        )
        with self._repo.transaction():
            self._repo.add_medication(medication)
        return medication

    def create_protocol(
        self, user_id: str, *, medication_id: str, name: str, content: VersionContent
    ) -> ProtocolVersion:
        """A new protocol. `name` is only an optional addition to the generated name (V3-12)."""
        actor = self._actor(user_id, UserRole.EDITOR)
        with self._repo.transaction():
            self._repo.get_medication(medication_id)
            protocol = Protocol(self._repo.new_id(), medication_id, name.strip())
            self._repo.add_protocol(protocol)
            version = ProtocolVersion.create_first_draft(
                id=self._repo.new_id(),
                protocol_id=protocol.id,
                author=actor,
                content=content,
                at=self._clock.now(),
            )
            self._repo.save_version(version)
        return version

    def derive_draft(self, user_id: str, version_id: str) -> ProtocolVersion:
        actor = self._actor(user_id, UserRole.EDITOR)
        with self._repo.transaction():
            base = self._repo.get_version(version_id)
            versions = activate(self._repo, base.protocol_id, self._clock)
            if any(v.state in OPEN_STATES for v in versions):
                raise OpenChangeExistsError("this protocol already has a change in progress")
            base = self._repo.get_version(version_id)
            draft = base.derive_draft(id=self._repo.new_id(), author=actor, at=self._clock.now())
            self._repo.save_version(draft)
        return draft

    def edit_draft(
        self, user_id: str, version_id: str, *, content: VersionContent, change_reason: str
    ) -> ProtocolVersion:
        return self._transition(
            user_id,
            version_id,
            lambda v, actor: v.edit(
                actor, content=content, change_reason=change_reason, at=self._clock.now()
            ),
        )

    # --- lifecycle --------------------------------------------------------------------------

    def submit(self, user_id: str, version_id: str) -> ProtocolVersion:
        self._require_same_identity(version_id)
        return self._transition(
            user_id,
            version_id,
            lambda v, actor: v.submit(
                actor,
                at=self._clock.now(),
                rounding_keys=self._registry.keys(),
                setup=self._setup(v.content),
            ),
        )

    def reject(self, user_id: str, version_id: str, *, reason: str) -> ProtocolVersion:
        return self._transition(
            user_id,
            version_id,
            lambda v, actor: v.reject(actor, reason=reason, at=self._clock.now()),
        )

    def approve(self, user_id: str, version_id: str, *, effective_from: date) -> ProtocolVersion:
        """Approve with a start date; if the date is today, the version is in force at once."""
        self._require_same_identity(version_id)
        version = self._transition(
            user_id,
            version_id,
            lambda v, actor: v.approve(
                actor,
                effective_from=effective_from,
                today=self._clock.today(),
                at=self._clock.now(),
                rounding_keys=self._registry.keys(),
                setup=self._setup(v.content),
            ),
        )
        with self._repo.transaction():
            activate(self._repo, version.protocol_id, self._clock)
            return self._repo.get_version(version_id)

    def withdraw(
        self, user_id: str, version_id: str, *, reason: str, fallback_note: str
    ) -> ProtocolVersion:
        return self._transition(
            user_id,
            version_id,
            lambda v, actor: v.withdraw(
                actor, reason=reason, fallback_note=fallback_note, at=self._clock.now()
            ),
        )

    # --- device profiles --------------------------------------------------------------------

    def save_device_profile(self, user_id: str, profile: DeviceProfile) -> DeviceProfile:
        """Edit unused profiles; an approval makes the referenced profile immutable."""
        actor = self._actor(user_id, UserRole.EDITOR)
        if not profile.name.strip():
            raise GovernanceError("a device profile needs a name")
        with self._repo.transaction():
            if self._repo.get_device_profile(profile.id) == profile:
                return profile  # an idempotent save must not rewrite approval history
            if any(
                version.content.device_profile_id == profile.id
                and version.state not in {StateName.DRAFT, StateName.IN_REVIEW}
                for protocol in self._repo.list_protocols()
                for version in self._repo.versions_of(protocol.id)
            ):
                raise GuardFailedError(
                    "an approved protocol uses this device; "
                    "create a new profile and approve a new protocol version",
                    [
                        Finding(
                            "device_profile_in_use",
                            Severity.BLOCK,
                            "create a new profile and approve a new protocol version",
                            {"device": profile.name},
                        )
                    ],
                )
            self._repo.save_device_profile(
                DeviceProfileChange(profile, self._clock.now(), actor.user_id)
            )
        return profile

    def device_profile_history(self, user_id: str, profile_id: str) -> list[DeviceProfileChange]:
        self._actor(user_id, UserRole.EDITOR, UserRole.APPROVER)
        return self._repo.device_profile_history(profile_id)

    # --- helpers ----------------------------------------------------------------------------

    def _evaluate(self, content: VersionContent, protocol_id: str | None = None) -> Evaluation:
        setup = self._setup(content)
        findings = content.validate(self._registry.keys(), setup)
        if protocol_id is not None:
            findings += self._identity_findings(protocol_id, content)
        return Evaluation(tuple(findings), tuple(content.evaluate_cases(setup)))

    def _title(
        self, protocol: Protocol, medication: Medication, content: VersionContent
    ) -> ProtocolTitle:
        device = (
            self._repo.get_device_profile(content.device_profile_id)
            if content.device_profile_id
            else None
        )
        return title_of(
            medication.name, content.scheme, content.weight_scope, device, protocol.name
        )

    def _identity_findings(self, protocol_id: str, content: VersionContent) -> list[Finding]:
        """Strength, carrier, syringe and weight range are fixed once a version was approved.

        They make up the protocol's name, so a syringe made up from an older version always
        matches it. A different value is a new protocol (copy this one as a template).
        """
        with self._repo.transaction():
            protocol = self._repo.get_protocol(protocol_id)
            approved = [v for v in self._repo.versions_of(protocol_id) if v.state in EVER_APPROVED]
            if not approved:
                return []
            medication = self._repo.get_medication(protocol.medication_id)
            anchor = self._title(
                protocol, medication, max(approved, key=lambda v: v.number).content
            )
            current = self._title(protocol, medication, content)
        changed = [
            part
            for part, before, after in zip(
                _IDENTITY_PARTS, anchor.identity, current.identity, strict=True
            )
            if before != after
        ]
        if not changed:
            return []
        return [
            Finding(
                IDENTITY_CHANGED,
                Severity.BLOCK,
                "strength, carrier, syringe and weight range are part of the protocol name and "
                "cannot change; create a new protocol from this one instead",
                {"fields": ", ".join(changed), "name": anchor.text()},
            )
        ]

    def _require_same_identity(self, version_id: str) -> None:
        with self._repo.transaction():
            version = self._repo.get_version(version_id)
        findings = self._identity_findings(version.protocol_id, version.content)
        if findings:
            raise GuardFailedError(findings[0].message, findings)

    def _setup(self, content: VersionContent) -> SingleDoseSetup | None:
        """The protocol's rounding rule and device, for single-dose evaluation at approval."""
        if content.rounding_policy_key not in self._registry.keys():  # noqa: SIM118
            return None
        device = (
            self._repo.get_device_profile(content.device_profile_id)
            if content.device_profile_id
            else None
        )
        return SingleDoseSetup(self._registry.get(content.rounding_policy_key), device)

    def _transition(self, user_id: str, version_id: str, action: _Action) -> ProtocolVersion:
        actor = self._actor(user_id)
        with self._repo.transaction():
            version = self._repo.get_version(version_id)
            action(version, actor)
            self._repo.save_version(version)
        return version

    def _actor(self, user_id: str, *roles: UserRole) -> Actor:
        try:
            actor = self._users.get_actor(user_id)
        except NotFoundError:
            raise PermissionDeniedError("unknown user") from None
        if roles and not any(actor.has(role) for role in roles):
            needed = " or ".join(r.value for r in roles)
            raise PermissionDeniedError(f"the {needed} role is needed")
        return actor


type _Action = Callable[[ProtocolVersion, Actor], None]


def _overview(version: ProtocolVersion, today: date) -> VersionOverview:
    return VersionOverview(
        version_id=version.id,
        number=version.number,
        state=version.state,
        author=version.author,
        reviewer=version.reviewer,
        effective_from=version.effective_from,
        review_due=version.content.review_due,
        review_overdue=version.is_review_overdue(today),
        fictitious=version.content.fictitious,
    )
