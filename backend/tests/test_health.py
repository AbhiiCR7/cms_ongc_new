from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def client(docs: bool) -> TestClient:
    return TestClient(create_app(Settings(enable_api_docs=docs)))


def test_health_returns_ok():
    response = client(docs=False).get("/api/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_docs_are_off_when_disabled():
    api = client(docs=False)
    assert api.get("/docs").status_code == 404
    assert api.get("/openapi.json").status_code == 404


def test_api_docs_are_on_when_enabled():
    assert client(docs=True).get("/docs").status_code == 200
