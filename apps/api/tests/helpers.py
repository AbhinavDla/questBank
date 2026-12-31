from fastapi.testclient import TestClient


def register(client: TestClient, email: str, name: str) -> TestClient:
    response = client.post(
        "/auth/signup",
        json={
            "email": email,
            "password": "correct horse battery",
            "display_name": name,
            "timezone": "America/Los_Angeles",
        },
    )
    assert response.status_code == 201, response.text
    return client
