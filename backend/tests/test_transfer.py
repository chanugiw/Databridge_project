"""Transfer endpoint tests with happy/error path coverage."""

from fastapi.testclient import TestClient


def _create_sqlite_connection(client: TestClient, name: str, file_name: str) -> int:
    response = client.post(
        "/api/connections/",
        json={
            "name": name,
            "db_type": "sqlite",
            "database_name": file_name,
            "sqlite_path": file_name,
        },
    )
    assert response.status_code == 201
    return response.json()["id"]


def test_create_transfer_job_happy_path(client: TestClient) -> None:
    """Creating a transfer job with two user-owned connections should succeed."""
    source_id = _create_sqlite_connection(client, "Src", "transfer_src.db")
    destination_id = _create_sqlite_connection(client, "Dst", "transfer_dst.db")

    response = client.post(
        "/api/transfers/",
        json={
            "source_connection_id": source_id,
            "destination_connection_id": destination_id,
            "source_table": "source_table",
            "destination_table": "destination_table",
        },
    )

    assert response.status_code == 201
    payload = response.json()
    assert payload["source_connection_id"] == source_id
    assert payload["destination_connection_id"] == destination_id
    assert payload["status"] in {"pending", "running", "failed", "completed", "cancelled"}


def test_create_transfer_job_rejects_same_connection(client: TestClient) -> None:
    """Validation should reject transfer jobs where source equals destination."""
    source_id = _create_sqlite_connection(client, "Single", "single.db")

    response = client.post(
        "/api/transfers/",
        json={
            "source_connection_id": source_id,
            "destination_connection_id": source_id,
            "source_table": "table_a",
            "destination_table": "table_b",
        },
    )

    assert response.status_code == 422
