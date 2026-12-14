import sys

from fastapi.testclient import TestClient

from backend.app.main import app


def test_python_runtime_matches_pin():
    assert sys.version_info[:3] == (3, 12, 16)


def test_pinned_dependency_versions():
    import asyncpg
    import fastapi
    import pydantic
    import uvicorn

    assert fastapi.__version__ == "0.167.0"
    assert uvicorn.__version__ == "0.56.0"
    assert pydantic.__version__ == "2.14.4"
    assert asyncpg.__version__ == "0.32.0"


def test_healthz_returns_ok_json():
    client = TestClient(app)
    response = client.get("/api/healthz")
    assert response.status_code == 200
    assert response.headers["content-type"].startswith("application/json")
    assert response.json() == {"status": "ok"}


def test_missing_postgres_configuration_does_not_prevent_liveness(monkeypatch):
    monkeypatch.delenv("RAG_POSTGRES_HOST", raising=False)
    with TestClient(app) as client:
        assert client.get("/api/healthz").json() == {"status": "ok"}
        response = client.get("/api/readyz")
        assert response.status_code == 503
        assert response.json() == {"status": "unavailable"}
