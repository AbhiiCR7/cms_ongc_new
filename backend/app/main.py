"""Entry point of the backend. Start with: uvicorn app.main:app --reload"""

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from app.config import Settings, settings
from app.db import database_is_up, make_engine


def create_app(config: Settings = settings) -> FastAPI:
    # The built-in /docs page loads scripts from the internet, so it is
    # switched off unless a developer turns it on in .env.
    app = FastAPI(
        title="SmartDesk AI",
        docs_url="/docs" if config.enable_api_docs else None,
        redoc_url=None,
        openapi_url="/openapi.json" if config.enable_api_docs else None,
    )
    engine = make_engine(config)

    @app.get("/api/health")
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @app.get("/api/health/db")
    def health_db():
        if database_is_up(engine):
            return {"status": "ok"}
        # Never send the real error to the browser: it can reveal server details.
        return JSONResponse(
            status_code=503,
            content={
                "error": {
                    "code": "database_unavailable",
                    "message": "The database is not reachable.",
                }
            },
        )

    return app


app = create_app()
