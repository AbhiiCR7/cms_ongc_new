"""Backend used only by the browser tests (frontend: npm run e2e).

It wipes and recreates the database "smartdesk_e2e", adds the fake users and
serves on port 8001. Your normal database is never touched.
"""

from pathlib import Path

import uvicorn
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from app.config import Settings
from app.main import create_app
from scripts.seed import seed

E2E_DB = "smartdesk_e2e"
E2E_PASSWORD = "E2e-password-123"  # only for the throwaway test database


def main() -> None:
    admin = create_engine(Settings().database_url, isolation_level="AUTOCOMMIT")
    with admin.connect() as connection:
        connection.execute(text(f"DROP DATABASE IF EXISTS {E2E_DB} WITH (FORCE)"))
        connection.execute(text(f"CREATE DATABASE {E2E_DB}"))
    admin.dispose()

    config = Settings(postgres_db=E2E_DB, cookie_secure=False)
    alembic = Config(str(Path(__file__).resolve().parents[1] / "alembic.ini"))
    alembic.attributes["database_url"] = config.database_url
    command.upgrade(alembic, "head")

    app = create_app(config)
    with Session(app.state.engine) as db:
        seed(db, E2E_PASSWORD)
    uvicorn.run(app, host="127.0.0.1", port=8001, log_level="warning")


if __name__ == "__main__":
    main()
