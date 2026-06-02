"""Connection endpoint tests with happy/error path coverage."""

from fastapi.testclient import TestClient


def test_create_and_list_connections(client: TestClient) -> None:
    """Create a SQLite connection and ensure it appears in list results."""
    create_payload = {
        "name": "Source DB",
        "db_type": "sqlite",
        "database_name": "source.db",
        "sqlite_path": "source.db",
    }

    create_response = client.post("/api/connections/", json=create_payload)

    assert create_response.status_code == 201
    connection = create_response.json()
    assert connection["name"] == "Source DB"
    assert connection["db_type"] == "sqlite"

    list_response = client.get("/api/connections/")
    assert list_response.status_code == 200
    assert any(item["id"] == connection["id"] for item in list_response.json())


def test_create_connection_invalid_port_returns_422(client: TestClient) -> None:
    """Payload validation should reject out-of-range TCP port values."""
    response = client.post(
        "/api/connections/",
        json={
            "name": "Bad Port",
            "db_type": "postgresql",
            "database_name": "db",
            "host": "localhost",
            "port": 70000,
        },
    )

    assert response.status_code == 422


def test_get_missing_connection_returns_404(client: TestClient) -> None:
    """Requesting an unknown connection should return not found."""
    response = client.get("/api/connections/999999")

    assert response.status_code == 404
