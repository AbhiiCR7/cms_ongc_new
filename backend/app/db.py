"""Database connection. Only backend code talks to the database."""

from collections.abc import Iterator

from fastapi import Request
from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from app.config import Settings


def make_engine(config: Settings) -> Engine:
    # Creating an engine does not connect yet; it connects on first use.
    return create_engine(
        config.database_url,
        pool_pre_ping=True,
        pool_size=config.db_pool_size,
        max_overflow=config.db_max_overflow,
        pool_timeout=config.db_pool_timeout,
        connect_args={"connect_timeout": 3},
    )


def database_is_up(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False


def get_db(request: Request) -> Iterator[Session]:
    """One database session per request. Uncommitted work is discarded."""
    with Session(request.app.state.engine, expire_on_commit=False) as session:
        yield session
