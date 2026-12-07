"""These tests need the database: run "docker compose up -d" first."""

from fastapi.testclient import TestClient
from sqlalchemy import text

from app.config import Settings
from app.db import make_engine
from app.main import create_app


def test_database_health_is_ok():
    response = TestClient(create_app(Settings())).get("/api/v1/health/db")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_database_down_gives_503_without_secrets():
    broken = Settings(postgres_port=1, postgres_password="very-secret-value")
    response = TestClient(create_app(broken)).get("/api/v1/health/db")
    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "very-secret-value" not in response.text


def test_pgvector_finds_the_nearest_vector():
    engine = make_engine(Settings())
    with engine.connect() as connection:
        # Everything here is rolled back, so the database is left unchanged.
        connection.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        nearest = connection.execute(
            text(
                "SELECT name FROM (VALUES "
                "('near', '[1,1,0]'::vector), ('far', '[0,0,1]'::vector)) "
                "AS items(name, v) ORDER BY v <=> '[1,0.9,0]'::vector LIMIT 1"
            )
        ).scalar_one()
        connection.rollback()
    assert nearest == "near"
