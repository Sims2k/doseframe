"""Request dependencies: the container, the signed-in person, and ward access."""

from __future__ import annotations

import hmac
import time
from typing import Annotated

from fastapi import Depends, Request

from doseframe import NotFoundError
from doseframe_hospital.adapters.api.errors import ApiError
from doseframe_hospital.adapters.api.services import ApiServices


def get_services(request: Request) -> ApiServices:
    return request.app.state.services


Container = Annotated[ApiServices, Depends(get_services)]


def require_ward_access(request: Request, container: Container) -> None:
    """With a configured ward token, the calculator needs the ward to have unlocked it."""
    if container.ward_access_token is None:
        return
    if request.session.get("ward") is not True:
        raise ApiError(401, "ward_locked", "enter the ward access code")


def check_ward_token(container: ApiServices, token: str) -> bool:
    expected = container.ward_access_token
    return expected is not None and hmac.compare_digest(expected.encode(), token.encode())


def current_user(request: Request, container: Container) -> str:
    """The signed-in user's id. Sessions end after the configured idle time."""
    user_id = request.session.get("user_id")
    seen = request.session.get("seen")
    idle = container.session_idle_minutes * 60
    if not isinstance(user_id, str) or not isinstance(seen, (int, float)):
        raise ApiError(401, "not_signed_in", "please sign in")
    if time.time() - seen > idle:
        request.session.pop("user_id", None)
        raise ApiError(401, "session_expired", "the session has ended, please sign in again")
    try:
        container.users.get_actor(user_id)
    except NotFoundError:
        request.session.pop("user_id", None)
        raise ApiError(401, "not_signed_in", "please sign in") from None
    request.session["seen"] = time.time()
    return user_id


UserId = Annotated[str, Depends(current_user)]
