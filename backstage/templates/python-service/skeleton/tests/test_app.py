from fastapi.testclient import TestClient

from app.main import app


def test_health():
    assert TestClient(app).get("/healthz").json() == {"status": "ok"}


def test_ready():
    assert TestClient(app).get("/readyz").json() == {"status": "ready"}


def test_root_identifies_service():
    body = TestClient(app).get("/").json()
    assert body["service"] == "${{ values.name }}"
    assert body["tier"] == "${{ values.tier }}"
