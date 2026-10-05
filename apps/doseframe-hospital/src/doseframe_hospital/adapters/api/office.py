"""The protocol office, sign-in, and account administration."""

from __future__ import annotations

import time
from typing import Any

from fastapi import APIRouter, Request

from doseframe import (
    DeviceProfile,
    NotFoundError,
    ProtocolVersion,
    StateName,
    UserRole,
)
from doseframe_hospital.adapters.api import presenters
from doseframe_hospital.adapters.api.deps import Container, UserId, check_ward_token
from doseframe_hospital.adapters.api.errors import ApiError
from doseframe_hospital.adapters.api.schemas import (
    ApproveIn,
    DeviceProfileIn,
    EditIn,
    EvaluateIn,
    LoginIn,
    MedicationIn,
    ProtocolIn,
    ReasonIn,
    UserChangeIn,
    UserIn,
    WardUnlockIn,
    WithdrawIn,
)
from doseframe_hospital.adapters.api.services import ApiServices
from doseframe_hospital.adapters.persistence.users import Account

auth = APIRouter(prefix="/api/auth", tags=["auth"])
office = APIRouter(prefix="/api", tags=["protocol office"])
admin = APIRouter(prefix="/api/users", tags=["accounts"])

# --- sign-in --------------------------------------------------------------------------------


@auth.post("/login")
def login(body: LoginIn, request: Request, container: Container) -> dict[str, Any]:
    account = container.users.authenticate(body.username, body.password)
    if account is None:
        raise ApiError(401, "login_failed", "username or password is wrong")
    request.session["user_id"] = account.id
    request.session["seen"] = time.time()
    return _account(account)


@auth.post("/logout")
def logout(request: Request) -> dict[str, bool]:
    request.session.pop("user_id", None)
    request.session.pop("seen", None)
    return {"ok": True}


@auth.get("/me")
def me(user_id: UserId, container: Container) -> dict[str, Any]:
    return _account(container.users.get(user_id))


@auth.get("/ward")
def ward_status(request: Request, container: Container) -> dict[str, bool]:
    required = container.ward_access_token is not None
    return {"required": required, "unlocked": not required or request.session.get("ward") is True}


@auth.post("/ward")
def ward_unlock(body: WardUnlockIn, request: Request, container: Container) -> dict[str, bool]:
    if not check_ward_token(container, body.token):
        raise ApiError(401, "ward_code_wrong", "the ward access code is wrong")
    request.session["ward"] = True
    return {"required": True, "unlocked": True}


# --- protocol office ------------------------------------------------------------------------


def _person(container: ApiServices, user_id: str | None) -> str | None:
    """Show people by name; an account that no longer exists keeps its id."""
    if user_id is None:
        return None
    try:
        return container.users.get(user_id).display_name
    except NotFoundError:
        return user_id


@office.get("/protocols")
def list_protocols(user_id: UserId, container: Container) -> list[dict[str, Any]]:
    return [
        {
            "protocol": {"id": o.protocol.id, "name": o.protocol.name},
            "medication": {"id": o.medication.id, "name": o.medication.name},
            "versions": [
                {
                    "version_id": v.version_id,
                    "number": v.number,
                    "state": v.state.value,
                    "author": _person(container, v.author),
                    "reviewer": _person(container, v.reviewer),
                    "effective_from": v.effective_from.isoformat() if v.effective_from else None,
                    "review_due": v.review_due.isoformat() if v.review_due else None,
                    "review_overdue": v.review_overdue,
                    "fictitious": v.fictitious,
                }
                for v in o.versions
            ],
        }
        for o in container.office.list_protocols(user_id)
    ]


@office.get("/office/medications")
def all_medications(user_id: UserId, container: Container) -> list[dict[str, str]]:
    container.office.list_protocols(user_id)  # checks the role
    return [{"id": m.id, "name": m.name} for m in container.repo.list_medications()]


@office.post("/office/medications")
def create_medication(body: MedicationIn, user_id: UserId, container: Container) -> dict[str, str]:
    m = container.office.create_medication(
        user_id,
        name=body.name,
        active_ingredient=body.active_ingredient,
        trade_names=body.trade_names,
    )
    return {"id": m.id, "name": m.name}


@office.post("/protocols")
def create_protocol(body: ProtocolIn, user_id: UserId, container: Container) -> dict[str, Any]:
    content = container.codec.decode_content(body.content)
    version = container.office.create_protocol(
        user_id, medication_id=body.medication_id, name=body.name, content=content
    )
    return _detail(container, user_id, version)


@office.get("/versions/{version_id}")
def get_version(version_id: str, user_id: UserId, container: Container) -> dict[str, Any]:
    return _detail(container, user_id, container.office.get_version(user_id, version_id))


@office.get("/versions/{version_id}/diff")
def diff(version_id: str, user_id: UserId, container: Container) -> list[dict[str, Any]]:
    return [
        {"path": c.path, "before": c.before, "after": c.after}
        for c in container.office.diff(user_id, version_id)
    ]


@office.post("/versions/evaluate")
def evaluate(body: EvaluateIn, user_id: UserId, container: Container) -> dict[str, Any]:
    container.office.list_protocols(user_id)  # checks the role
    evaluation = container.office.evaluate(container.codec.decode_content(body.content))
    return {
        "submittable": evaluation.submittable,
        "findings": [presenters.finding(f) for f in evaluation.findings],
        "cases": [presenters.case_result(c) for c in evaluation.cases],
    }


@office.post("/versions/{version_id}/derive-draft")
def derive_draft(version_id: str, user_id: UserId, container: Container) -> dict[str, Any]:
    draft = container.office.derive_draft(user_id, version_id)
    return _detail(container, user_id, draft)


@office.put("/versions/{version_id}")
def edit(version_id: str, body: EditIn, user_id: UserId, container: Container) -> dict[str, Any]:
    content = container.codec.decode_content(body.content)
    version = container.office.edit_draft(
        user_id, version_id, content=content, change_reason=body.change_reason
    )
    return _detail(container, user_id, version)


@office.post("/versions/{version_id}/submit")
def submit(version_id: str, user_id: UserId, container: Container) -> dict[str, Any]:
    return _detail(container, user_id, container.office.submit(user_id, version_id))


@office.post("/versions/{version_id}/reject")
def reject(
    version_id: str, body: ReasonIn, user_id: UserId, container: Container
) -> dict[str, Any]:
    version = container.office.reject(user_id, version_id, reason=body.reason)
    return _detail(container, user_id, version)


@office.post("/versions/{version_id}/approve")
def approve(
    version_id: str, body: ApproveIn, user_id: UserId, container: Container
) -> dict[str, Any]:
    version = container.office.approve(user_id, version_id, effective_from=body.effective_from)
    return _detail(container, user_id, version)


@office.post("/versions/{version_id}/withdraw")
def withdraw(
    version_id: str, body: WithdrawIn, user_id: UserId, container: Container
) -> dict[str, Any]:
    version = container.office.withdraw(
        user_id, version_id, reason=body.reason, fallback_note=body.fallback_note
    )
    return _detail(container, user_id, version)


@office.get("/device-profiles")
def device_profiles(user_id: UserId, container: Container) -> list[Any]:
    container.office.list_protocols(user_id)  # checks the role
    return [container.codec.encode(p) for p in container.repo.list_device_profiles()]


@office.put("/device-profiles")
def save_device_profile(body: DeviceProfileIn, user_id: UserId, container: Container) -> Any:
    profile = container.codec.decode(DeviceProfile, body.profile, "profile")
    return container.codec.encode(container.office.save_device_profile(user_id, profile))


# --- accounts -------------------------------------------------------------------------------


@admin.get("")
def list_users(user_id: UserId, container: Container) -> list[dict[str, Any]]:
    _require_admin(container, user_id)
    return [_account(a) for a in container.users.all()]


@admin.post("")
def create_user(body: UserIn, user_id: UserId, container: Container) -> dict[str, Any]:
    _require_admin(container, user_id)
    account = container.users.create(
        username=body.username,
        display_name=body.display_name,
        password=body.password,
        roles=_roles(body.roles),
    )
    return _account(account)


@admin.patch("/{account_id}")
def change_user(
    account_id: str, body: UserChangeIn, user_id: UserId, container: Container
) -> dict[str, Any]:
    _require_admin(container, user_id)
    if account_id == user_id and body.active is False:
        raise ApiError(409, "not_allowed", "you cannot deactivate your own account")
    account = container.users.change(
        account_id,
        roles=_roles(body.roles) if body.roles is not None else None,
        active=body.active,
        password=body.password,
    )
    return _account(account)


# --- helpers --------------------------------------------------------------------------------


def _require_admin(container: ApiServices, user_id: str) -> None:
    if not container.users.get_actor(user_id).has(UserRole.ADMIN):
        raise ApiError(403, "permission_denied", "the admin role is needed")


def _roles(values: tuple[str, ...]) -> frozenset[UserRole]:
    try:
        return frozenset(UserRole(v) for v in values)
    except ValueError:
        raise ApiError(422, "invalid_role", "unknown role") from None


def _account(account: Account) -> dict[str, Any]:
    return {
        "id": account.id,
        "username": account.username,
        "display_name": account.display_name,
        "roles": sorted(r.value for r in account.roles),
        "active": account.active,
    }


def _detail(container: ApiServices, user_id: str, version: ProtocolVersion) -> dict[str, Any]:
    actor = container.users.get_actor(user_id)
    protocol = container.repo.get_protocol(version.protocol_id)
    medication = container.repo.get_medication(protocol.medication_id)
    evaluation = container.office.evaluate(version.content)
    is_author = actor.user_id == version.author
    approver = actor.has(UserRole.APPROVER)
    state = version.state
    return {
        "id": version.id,
        "protocol": {"id": protocol.id, "name": protocol.name},
        "medication": {"id": medication.id, "name": medication.name},
        "number": version.number,
        "state": state.value,
        "author": _person(container, version.author),
        "reviewer": _person(container, version.reviewer),
        "based_on": version.based_on,
        "change_reason": version.change_reason,
        "effective_from": version.effective_from.isoformat() if version.effective_from else None,
        "review_overdue": version.is_review_overdue(container.clock.today()),
        "content": container.codec.encode(version.content),
        "events": [
            {**e, "actor": _person(container, e["actor"])} for e in presenters.events(version)
        ],
        "evaluation": {
            "submittable": evaluation.submittable,
            "findings": [presenters.finding(f) for f in evaluation.findings],
            "cases": [presenters.case_result(c) for c in evaluation.cases],
        },
        "may": {
            "edit": state is StateName.DRAFT and is_author,
            "submit": state is StateName.DRAFT and is_author,
            "review": state is StateName.IN_REVIEW and approver and not is_author,
            "withdraw": approver
            and state in {StateName.APPROVED, StateName.PUBLISHED, StateName.SUPERSEDED},
            "derive": state is StateName.PUBLISHED and actor.has(UserRole.EDITOR),
        },
        "approval_reasons": {
            "not_author": not is_author,
            "approver_role": approver,
            "complete": evaluation.submittable,
            "cases_pass": all(c.passed for c in evaluation.cases) and bool(evaluation.cases),
        },
    }
