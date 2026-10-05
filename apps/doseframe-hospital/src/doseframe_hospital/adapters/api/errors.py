"""Error responses. None of them repeats a submitted value (privacy, BE-03)."""

from __future__ import annotations

from typing import Any

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from doseframe import (
    DoseframeError,
    GovernanceError,
    GuardFailedError,
    NotFoundError,
    PermissionDeniedError,
    RepositoryUnavailableError,
)


class ApiError(Exception):
    def __init__(self, status: int, code: str, message: str, **extra: Any) -> None:
        super().__init__(message)
        self.status = status
        self.code = code
        self.message = message
        self.extra = extra


def _body(code: str, message: str, **extra: Any) -> dict[str, Any]:
    return {"error": {"code": code, "message": message, **extra}}


def install_error_handlers(app: FastAPI) -> None:
    from doseframe_hospital.adapters.api.presenters import finding  # noqa: PLC0415
    from doseframe_hospital.adapters.persistence.codec import CodecError  # noqa: PLC0415
    from doseframe_hospital.adapters.persistence.users import AccountError  # noqa: PLC0415

    @app.exception_handler(ApiError)
    async def _api(_: Request, exc: ApiError) -> JSONResponse:
        return JSONResponse(_body(exc.code, exc.message, **exc.extra), status_code=exc.status)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        # FastAPI's default answer echoes the submitted input; this one names fields only.
        fields = [".".join(str(p) for p in e.get("loc", ())) for e in exc.errors()]
        return JSONResponse(
            _body("invalid_request", "the request is not valid", fields=fields), status_code=422
        )

    @app.exception_handler(PermissionDeniedError)
    async def _forbidden(_: Request, exc: PermissionDeniedError) -> JSONResponse:
        return JSONResponse(_body("permission_denied", str(exc)), status_code=403)

    @app.exception_handler(NotFoundError)
    async def _not_found(_: Request, exc: NotFoundError) -> JSONResponse:
        return JSONResponse(_body("not_found", "not found"), status_code=404)

    @app.exception_handler(GuardFailedError)
    async def _guard(_: Request, exc: GuardFailedError) -> JSONResponse:
        findings = [finding(f) for f in exc.findings]
        return JSONResponse(_body("guard_failed", str(exc), findings=findings), status_code=409)

    @app.exception_handler(GovernanceError)
    async def _conflict(_: Request, exc: GovernanceError) -> JSONResponse:
        return JSONResponse(_body("not_allowed", str(exc)), status_code=409)

    @app.exception_handler(CodecError)
    async def _codec(_: Request, exc: CodecError) -> JSONResponse:
        return JSONResponse(_body("invalid_content", str(exc)), status_code=422)

    @app.exception_handler(AccountError)
    async def _account(_: Request, exc: AccountError) -> JSONResponse:
        return JSONResponse(_body("invalid_account", str(exc)), status_code=422)

    @app.exception_handler(RepositoryUnavailableError)
    async def _storage(_: Request, exc: RepositoryUnavailableError) -> JSONResponse:
        return JSONResponse(_body("storage_unavailable", str(exc)), status_code=503)

    @app.exception_handler(DoseframeError)
    async def _domain(_: Request, exc: DoseframeError) -> JSONResponse:
        return JSONResponse(_body("invalid_input", type(exc).__name__), status_code=422)

    @app.exception_handler(Exception)
    async def _unexpected(_: Request, exc: Exception) -> JSONResponse:
        return JSONResponse(_body("internal_error", "unexpected error"), status_code=500)
