"""Request dependencies: the container, the signed-in person, and ward access.

The session cookie holds four keys, read and written only through the helpers below.
"""

from __future__ import annotations

import hmac
import time
from typing import Annotated

from fastapi import Depends, Request

from doseframe import NotFoundError
from doseframe_hospital.adapters.api.errors import ApiError
from doseframe_hospital.adapters.api.services import ApiServices

_USER = "user_id"
_SEEN = "seen"
_WARD = "ward"
_SID = "sid"


def get_services(request: Request) -> ApiServices:
    return request.app.state.services


Container = Annotated[ApiServices, Depends(get_services)]


# --- the session ----------------------------------------------------------------------------


def start_session(request: Request, container: ApiServices, user_id: str) -> None:
    container.sessions.close(request.session.get(_SID))
    request.session[_SID] = container.sessions.open(user_id)
    request.session[_USER] = user_id
    request.session[_SEEN] = time.time()


def end_session(request: Request, container: ApiServices) -> None:
    """Signs the person out, also in every copy of the cookie. Ward access stays."""
    container.sessions.close(request.session.pop(_SID, None))
    request.session.pop(_USER, None)
    request.session.pop(_SEEN, None)


def client_key(request: Request, scope: str) -> str:
    """What the attempt limit counts under: what was tried, and from which address."""
    host = request.client.host if request.client else "unknown"
    return f"{scope}:{host}"


def unlock_ward(request: Request) -> None:
    request.session[_WARD] = True


def ward_unlocked(request: Request) -> bool:
    return request.session.get(_WARD) is True


# --- dependencies ---------------------------------------------------------------------------


def require_ward_access(request: Request, container: Container) -> None:
    """With a configured ward token, the calculator needs the ward to have unlocked it."""
    if container.ward_access_token is None:
        return
    if not ward_unlocked(request):
        raise ApiError(401, "ward_locked", "enter the ward access code")


def check_ward_token(container: ApiServices, token: str) -> bool:
    expected = container.ward_access_token
    return expected is not None and hmac.compare_digest(expected.encode(), token.encode())


def current_user(request: Request, container: Container) -> str:
    """The signed-in user's id. Sessions end after the configured idle time."""
    user_id = request.session.get(_USER)
    seen = request.session.get(_SEEN)
    idle = container.session_idle_minutes * 60
    if not isinstance(user_id, str) or not isinstance(seen, (int, float)):
        raise ApiError(401, "not_signed_in", "please sign in")
    if not container.sessions.is_live(request.session.get(_SID), user_id):
        end_session(request, container)
        raise ApiError(401, "not_signed_in", "please sign in")
    if time.time() - seen > idle:
        end_session(request, container)
        raise ApiError(401, "session_expired", "the session has ended, please sign in again")
    try:
        container.users.get_actor(user_id)
    except NotFoundError:
        end_session(request, container)
        raise ApiError(401, "not_signed_in", "please sign in") from None
    request.session[_SEEN] = time.time()
    return user_id


UserId = Annotated[str, Depends(current_user)]
