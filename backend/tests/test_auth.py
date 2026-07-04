from fastapi.testclient import TestClient

from app.main import app


def test_signup_login_and_me() -> None:
    client = TestClient(app)
    signup = client.post(
        "/api/v1/auth/signup",
        json={"email": "user@example.com", "password": "StrongPass123!", "full_name": "Test User"},
    )
    assert signup.status_code == 200
    token = signup.json()["access_token"]

    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me.status_code == 200
    assert me.json()["email"] == "user@example.com"

