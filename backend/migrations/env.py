"""Tells Alembic how to reach the database and what the tables should look like."""

import warnings

from alembic import context
from sqlalchemy import create_engine

from app.config import settings
from app.models import Base

# SQLAlchemy cannot read pgvector's column type back; models.py describes it.
warnings.filterwarnings("ignore", "Did not recognize type 'vector'")

# Tests pass their own database address; normal use reads .env.
url = context.config.attributes.get("database_url", settings.database_url)

engine = create_engine(url)
with engine.connect() as connection:
    context.configure(connection=connection, target_metadata=Base.metadata)
    with context.begin_transaction():
        context.run_migrations()
engine.dispose()
