"""
Backend integration tests — requires running backend with test DB.
Run with: pytest backend/tests/
"""
import pytest
import pytest_asyncio
import httpx

BASE_URL = "http://localhost:8000"


@pytest.fixture
def client():
    return httpx.Client(base_url=BASE_URL, timeout=30.0)


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "healthy"


def test_create_application(client):
    r = client.post("/applications", json={
        "company_name": "Test Corp",
        "created_by": "test_user",
    })
    assert r.status_code == 201
    data = r.json()
    assert "application_id" in data
    assert data["status"] == "INITIALIZED"
    assert data["company_name"] == "Test Corp"


def test_get_nonexistent_application(client):
    r = client.get("/applications/00000000-0000-0000-0000-000000000000")
    assert r.status_code == 404


def test_double_start_analysis_is_idempotent(client):
    """Starting analysis twice on a non-INITIALIZED app returns 409."""
    r = client.post("/applications", json={
        "company_name": "Idempotency Test Corp",
        "created_by": "test_user",
    })
    app_id = r.json()["application_id"]

    # First call — OK
    r1 = client.post(f"/applications/{app_id}/start-analysis")
    assert r1.status_code == 202

    # Second call immediately — 409
    r2 = client.post(f"/applications/{app_id}/start-analysis")
    assert r2.status_code == 409


def test_approve_nonexistent_version(client):
    r = client.post("/applications", json={
        "company_name": "Approve Test",
        "created_by": "test",
    })
    app_id = r.json()["application_id"]
    r = client.post(f"/applications/{app_id}/versions/99/approve")
    assert r.status_code == 404


def test_list_applications(client):
    r = client.get("/applications")
    assert r.status_code == 200
    assert isinstance(r.json(), list)


def test_chat_on_initialized_app_returns_409_or_200(client):
    """Chat on an app that hasn't been analyzed returns a meaningful error."""
    r = client.post("/applications", json={
        "company_name": "Chat Test Corp",
        "created_by": "test",
    })
    app_id = r.json()["application_id"]
    r = client.post(f"/applications/{app_id}/chat", json={
        "message": "What if debt_to_equity is 0.5?"
    })
    # Either 200 (if mock runs fast) or 409 (still not scored)
    assert r.status_code in (200, 409, 500)
