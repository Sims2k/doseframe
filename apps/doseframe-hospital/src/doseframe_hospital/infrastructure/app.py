"""The FastAPI application."""

from __future__ import annotations

import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.middleware.sessions import SessionMiddleware

from doseframe import Clock, RepositoryUnavailableError
from doseframe_hospital.adapters.api import calculator, office
from doseframe_hospital.adapters.api.errors import install_error_handlers
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.settings import Settings

log = logging.getLogger("doseframe_hospital")


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    container = DoseframeContainer.build(settings, clock)
    app = FastAPI(
        title="Doseframe",
        description="Perfusor calculation for one hospital. Study project, not a medical device.",
        version="0.1.0",
    )
    app.state.container = container
    app.state.services = container.services()
    install_error_handlers(app)

    @app.middleware("http")
    async def _contain_errors(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """Unexpected errors become a plain 500; the log names the error type only, never data."""
        try:
            return await call_next(request)
        except Exception as exc:
            log.error(
                "unexpected %s on %s %s", type(exc).__name__, request.method, request.url.path
            )
            body = {"error": {"code": "internal_error", "message": "unexpected error"}}
            return JSONResponse(body, status_code=500)

    app.add_middleware(
        SessionMiddleware,
        secret_key=settings.secret_key,
        session_cookie="doseframe_session",
        same_site="strict",
        https_only=settings.secure_cookies,
        max_age=None,
    )
    app.add_middleware(
        CORSMiddleware,
        allow_origins=list(settings.cors_origins),
        allow_credentials=True,
        allow_methods=["GET", "POST", "PUT", "PATCH"],
        allow_headers=["Content-Type"],
    )

    @app.get("/api/health", tags=["health"])
    def health() -> dict[str, str]:
        try:
            container.repo.list_medications()
        except RepositoryUnavailableError:
            return {"status": "degraded", "storage": "unavailable"}
        return {"status": "ok", "storage": "ok"}

    app.include_router(calculator.router)
    app.include_router(office.auth)
    app.include_router(office.office)
    app.include_router(office.admin)
    return app
