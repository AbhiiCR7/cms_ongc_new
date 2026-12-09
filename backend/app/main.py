"""Entry point of the backend. Start with: uvicorn app.main:app --reload"""

import asyncio
import uuid
from contextlib import asynccontextmanager, suppress

from fastapi import FastAPI, Request

from app import issue_types
from app.auth import router as auth_router
from app.auth.provider import LocalAuthProvider
from app.complaints import feedback as feedback_router
from app.complaints import manage as manage_router
from app.complaints import router as complaints_router
from app.config import Settings, settings
from app.db import database_is_up, make_engine
from app.errors import error_response, install_error_handlers
from app.knowledge import contacts as contacts_router
from app.knowledge import router as knowledge_router
from app.ai import router as ai_router
from app.ai.worker import Worker
from app.notifications import live
from app.notifications import router as notifications_router
from app.reports import router as reports_router
from app.users import router as users_router
from app.users import teams as teams_router
from app.web import add_security_headers, install_website

SAFE_METHODS = {"GET", "HEAD", "OPTIONS"}


def create_app(config: Settings = settings) -> FastAPI:
    @asynccontextmanager
    async def lifespan(app: FastAPI):
        # Pushes new notifications to open browsers while the server runs.
        task = asyncio.create_task(
            live.run(app.state.hub, app.state.engine, config.notify_poll_seconds)
        )
        # Reads approved solutions and writes complaint drafts in the background.
        worker = Worker(app.state.engine, config) if config.ai_enabled and config.ai_worker else None
        if worker:
            worker.start()
        try:
            yield
        finally:
            if worker:
                worker.stop()
            task.cancel()
            with suppress(asyncio.CancelledError):
                await task

    # The built-in /docs page loads scripts from the internet, so it is
    # switched off unless a developer turns it on in .env.
    app = FastAPI(
        title="SmartDesk AI",
        docs_url="/docs" if config.enable_api_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.enable_api_docs else None,
        lifespan=lifespan,
    )
    app.state.settings = config
    app.state.engine = make_engine(config)
    app.state.auth_provider = LocalAuthProvider()
    app.state.hub = live.Hub()
    install_error_handlers(app)

    @app.middleware("http")
    async def require_app_header(request: Request, call_next):
        # Always made here, never taken from the client (a client could fake it).
        request.state.request_id = uuid.uuid4().hex[:16]
        response = await guard(request, call_next)
        response.headers["X-Request-ID"] = request.state.request_id
        if config.web_dist:
            add_security_headers(request, response)
        return response

    async def guard(request: Request, call_next):
        # Another website cannot add this header, which blocks forged requests.
        if (
            request.method not in SAFE_METHODS
            and request.headers.get("x-requested-with") != "smartdesk"
        ):
            return error_response(request, 403, "missing_header", "Request not accepted.")
        # Refuse oversized uploads before the file is read from the network.
        length = request.headers.get("content-length", "")
        if (
            request.url.path.endswith("/files")
            and length.isdigit()
            and int(length) > config.max_upload_bytes + 1024 * 1024
        ):
            return error_response(
                request, 413, "file_too_large", f"The file is larger than {config.max_upload_mb} MB."
            )
        return await call_next(request)

    @app.get("/api/v1/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/v1/health/db")
    def health_db(request: Request):
        if database_is_up(app.state.engine):
            return {"status": "ok"}
        # Never send the real error to the browser: it can reveal server details.
        return error_response(
            request, 503, "database_unavailable", "The database is not reachable."
        )

    app.include_router(auth_router.router)
    app.include_router(users_router.router)
    app.include_router(teams_router.router)
    app.include_router(issue_types.router)
    app.include_router(complaints_router.router)
    app.include_router(complaints_router.files_router)
    app.include_router(manage_router.router)
    app.include_router(feedback_router.router)
    app.include_router(notifications_router.router)
    app.include_router(reports_router.router)
    app.include_router(knowledge_router.router)
    app.include_router(contacts_router.router)
    app.include_router(ai_router.router)
    if config.web_dist:  # last: it answers every path the API does not
        install_website(app, config.web_dist_path)
    return app


app = create_app()
