"""The protocol office, sign-in, and account administration.

The routers translate HTTP to use cases and results to JSON; the rules live in the library's
`ProtocolOffice` and in `AccountAdministration`.
"""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Request

from doseframe import (
    DeviceProfile,
    DoseframeError,
    ProtocolVersion,
    Role,
    dose_unit_options,
    parse_unit,
)
from doseframe.units import require_role
from doseframe_hospital.adapters.api import presenters
from doseframe_hospital.adapters.api.deps import (
    Container,
    UserId,
    check_ward_token,
    client_key,
    end_session,
    start_session,
    unlock_ward,
    ward_unlocked,
)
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
    key = client_key(request, "login")
    container.attempts.check(key)
    account = container.users.authenticate(body.username, body.password)
    if account is None:
        container.attempts.fail(key)
        raise ApiError(401, "login_failed", "username or password is wrong")
    container.attempts.clear(key)
    start_session(request, container, account.id)
    return _account(account)


@auth.post("/logout")
def logout(request: Request, container: Container) -> dict[str, bool]:
    end_session(request, container)
    return {"ok": True}


@auth.get("/me")
def me(user_id: UserId, container: Container) -> dict[str, Any]:
    return _account(container.users.get(user_id))


@auth.get("/ward")
def ward_status(request: Request, container: Container) -> dict[str, bool]:
    required = container.ward_access_token is not None
    return {"required": required, "unlocked": not required or ward_unlocked(request)}


@auth.post("/ward")
def ward_unlock(body: WardUnlockIn, request: Request, container: Container) -> dict[str, bool]:
    key = client_key(request, "ward")
    container.attempts.check(key)
    if not check_ward_token(container, body.token):
        container.attempts.fail(key)
        raise ApiError(401, "ward_code_wrong", "the ward access code is wrong")
    container.attempts.clear(key)
    unlock_ward(request)
    return {"required": True, "unlocked": True}


# --- protocol office ------------------------------------------------------------------------


@office.get("/protocols")
def list_protocols(user_id: UserId, container: Container) -> list[dict[str, Any]]:
    overviews = container.office.list_protocols(user_id)
    names = container.users.display_names(presenters.people(*overviews))
    return [presenters.protocol_overview(o, names) for o in overviews]


@office.get("/office/unit-options")
def office_unit_options(dose_unit: str, user_id: UserId) -> dict[str, Any]:
    try:
        default = require_role(parse_unit(dose_unit), Role.DOSE)
    except DoseframeError:
        raise ApiError(422, "invalid_unit", "not a dose unit") from None
    return presenters.unit_options(dose_unit_options(default))


@office.get("/office/medications")
def all_medications(user_id: UserId, container: Container) -> list[dict[str, str]]:
    return [{"id": m.id, "name": m.name} for m in container.office.list_medications(user_id)]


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
    return _detail(container, user_id, version_id)


@office.get("/versions/{version_id}/diff")
def diff(version_id: str, user_id: UserId, container: Container) -> list[dict[str, Any]]:
    return [
        {"path": c.path, "before": c.before, "after": c.after}
        for c in container.office.diff(user_id, version_id)
    ]


@office.post("/versions/evaluate")
def evaluate(body: EvaluateIn, user_id: UserId, container: Container) -> dict[str, Any]:
    content = container.codec.decode_content(body.content)
    return presenters.evaluation(container.office.evaluate(user_id, content))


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
    return [container.codec.encode(p) for p in container.office.list_device_profiles(user_id)]


@office.put("/device-profiles")
def save_device_profile(body: DeviceProfileIn, user_id: UserId, container: Container) -> Any:
    profile = container.codec.decode(DeviceProfile, body.profile, "profile")
    return container.codec.encode(container.office.save_device_profile(user_id, profile))


@office.get("/device-profiles/{profile_id}/history")
def device_profile_history(
    profile_id: str, user_id: UserId, container: Container
) -> list[dict[str, Any]]:
    changes = container.office.device_profile_history(user_id, profile_id)
    names = container.users.display_names(c.actor for c in changes)
    return [
        {
            "at": c.at.isoformat(),
            "actor": names.get(c.actor, c.actor),
            "profile": container.codec.encode(c.profile),
        }
        for c in changes
    ]


# --- accounts -------------------------------------------------------------------------------


@admin.get("")
def list_users(user_id: UserId, container: Container) -> list[dict[str, Any]]:
    return [_account(a) for a in container.accounts.all(user_id)]


@admin.post("")
def create_user(body: UserIn, user_id: UserId, container: Container) -> dict[str, Any]:
    account = container.accounts.create(
        user_id,
        username=body.username,
        display_name=body.display_name,
        password=body.password,
        roles=body.roles,
    )
    return _account(account)


@admin.patch("/{account_id}")
def change_user(
    account_id: str, body: UserChangeIn, user_id: UserId, container: Container
) -> dict[str, Any]:
    account = container.accounts.change(
        user_id, account_id, roles=body.roles, active=body.active, password=body.password
    )
    return _account(account)


# --- helpers --------------------------------------------------------------------------------


def _account(account: Account) -> dict[str, Any]:
    return {
        "id": account.id,
        "username": account.username,
        "display_name": account.display_name,
        "roles": sorted(r.value for r in account.roles),
        "active": account.active,
    }


def _detail(container: ApiServices, user_id: str, version: ProtocolVersion | str) -> dict[str, Any]:
    """The version as the signed-in person sees it after any office action."""
    version_id = version if isinstance(version, str) else version.id
    detail = container.office.version_detail(user_id, version_id)
    names = container.users.display_names(presenters.people(detail))
    content = container.codec.encode(detail.version.content)
    return presenters.version_detail(detail, content, names)
