from fastapi.testclient import TestClient


def register(
    client: TestClient, email: str, name: str, practice: bool = False
) -> TestClient:
    """Most tests are about real stakes, so the practice week is over."""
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
    if not practice:
        client.post("/me/practice-week/end")
    return client
