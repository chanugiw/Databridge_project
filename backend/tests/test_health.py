"""Health endpoint tests."""

from fastapi.testclient import TestClient


def test_health_check_returns_service_status(client: TestClient) -> None:
    """Health endpoint should return expected status payload."""
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "service": "DataBridge API",
        "version": "1.0.0",
    }
