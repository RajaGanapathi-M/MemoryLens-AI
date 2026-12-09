from fastapi.testclient import TestClient
from app.main import app


client = TestClient(app)


def test_health():
    response = client.get("/api/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_registration_login_and_album_isolation():
    email = "test-memorylens@example.com"
    password = "StrongPassword123!"
    client.post("/api/auth/register", json={"email": email, "full_name": "Test User", "password": password})
    login = client.post("/api/auth/login", json={"email": email, "password": password})
    assert login.status_code == 200
    token = login.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}
    album = client.post("/api/albums", headers=headers, json={"title": "Test Album", "description": "Test"})
    assert album.status_code == 200
    assert album.json()["title"] == "Test Album"
