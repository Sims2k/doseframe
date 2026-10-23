"""The FastAPI application."""

from __future__ import annotations

import logging
import time
from collections.abc import Awaitable, Callable
from importlib.metadata import version

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from starlette.middleware.sessions import SessionMiddleware

from doseframe import Clock, RepositoryUnavailableError
from doseframe_hospital.adapters.api import calculator, office
from doseframe_hospital.adapters.api.errors import install_error_handlers, unexpected_error
from doseframe_hospital.infrastructure.container import DoseframeContainer
from doseframe_hospital.infrastructure.settings import Settings

log = logging.getLogger("doseframe_hospital.access")


def _configure_logging() -> None:
    """Our own access log replaces uvicorn's, which would add the client address and query."""
    app_log = logging.getLogger("doseframe_hospital")
    if not app_log.handlers:
        handler = logging.StreamHandler()
        handler.setFormatter(logging.Formatter("%(asctime)s %(levelname)s %(name)s %(message)s"))
        app_log.addHandler(handler)
        app_log.setLevel(logging.INFO)


def create_app(settings: Settings | None = None, clock: Clock | None = None) -> FastAPI:
    settings = settings or Settings.from_env()
    _configure_logging()
    container = DoseframeContainer.build(settings, clock)
    app = FastAPI(
        title="Doseframe",
        description="Perfusor calculation for one hospital. Study project, not a medical device.",
        version=version("doseframe-hospital"),
    )
    app.state.container = container
    app.state.services = container.services()
    install_error_handlers(app)

    @app.middleware("http")
    async def _log_and_contain(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """The access log holds method, path, status and time only: no query, body or address.

        Unexpected errors become a plain 500 that names the error type only, never data.
        """
        start = time.perf_counter()
        try:
            response = await call_next(request)
        except Exception as exc:
            response = unexpected_error(request, exc)
        ms = (time.perf_counter() - start) * 1000
        log.info("%s %s %s %.0fms", request.method, request.url.path, response.status_code, ms)
        return response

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
    def health() -> dict[str, str | bool]:
        disposable = settings.disposable_database
        try:
            container.repo.list_medications()
        except RepositoryUnavailableError:
            return {"status": "degraded", "storage": "unavailable", "disposable": disposable}
        return {"status": "ok", "storage": "ok", "disposable": disposable}

    app.include_router(calculator.router)
    app.include_router(office.auth)
    app.include_router(office.office)
    app.include_router(office.admin)
    return app
