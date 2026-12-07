from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def client(docs: bool) -> TestClient:
    return TestClient(create_app(Settings(enable_api_docs=docs)))


def test_health_returns_ok():
    response = client(docs=False).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_api_docs_are_off_when_disabled():
    api = client(docs=False)
    assert api.get("/docs").status_code == 404
    assert api.get("/openapi.json").status_code == 404


def test_api_docs_are_on_when_enabled():
    assert client(docs=True).get("/docs").status_code == 200


def test_every_response_has_a_request_id_and_errors_quote_it(new_client):
    client = new_client()
    ok = client.get("/api/v1/health")
    assert len(ok.headers["x-request-id"]) == 16

    missing = client.get("/api/v1/complaints")  # not signed in
    body = missing.json()["error"]
    assert body["code"] == "not_signed_in"
    assert body["request_id"] == missing.headers["x-request-id"]

    # Even a request refused before reaching any route carries one.
    refused = client.post("/api/v1/auth/login", json={}, headers={"X-Requested-With": ""})
    assert refused.status_code == 403 and refused.json()["error"]["request_id"]


def test_client_cannot_choose_the_request_id(new_client):
    response = new_client().get("/api/v1/health", headers={"X-Request-ID": "forged"})
    assert response.headers["x-request-id"] != "forged"


def test_no_free_database_connection_gives_a_quick_503(test_settings):
    """Every connection busy: the user gets a clear 503 quickly, not a hang or a 500."""
    import time

    from fastapi.testclient import TestClient

    from app.main import create_app
    from tests.conftest import HEADERS

    busy = create_app(
        test_settings.model_copy(update={"db_pool_size": 1, "db_max_overflow": 0, "db_pool_timeout": 1})
    )
    held = busy.state.engine.connect()  # take the only connection
    try:
        client = TestClient(busy, headers=HEADERS)
        started = time.perf_counter()
        response = client.post("/api/v1/auth/login", json={"username": "x", "password": "y" * 10})
        assert time.perf_counter() - started < 5
        assert response.status_code == 503
        assert response.json()["error"]["code"] == "server_busy"
        assert response.headers["retry-after"] == "5"
    finally:
        held.close()
        busy.state.engine.dispose()
