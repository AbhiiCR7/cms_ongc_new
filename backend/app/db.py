"""Database connection. Only backend code talks to the database."""

from sqlalchemy import Engine, create_engine, text
from sqlalchemy.exc import SQLAlchemyError

from app.config import Settings


def make_engine(config: Settings) -> Engine:
    # Creating an engine does not connect yet; it connects on first use.
    return create_engine(
        config.database_url,
        pool_pre_ping=True,
        connect_args={"connect_timeout": 3},
    )


def database_is_up(engine: Engine) -> bool:
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        return False
