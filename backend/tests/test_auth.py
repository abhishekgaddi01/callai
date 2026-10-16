import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_user_registration_and_login(client: AsyncClient):
    # 1. Register a new user
    register_payload = {
        "email": "priya.sharma@example.com",
        "password": "SecurePassword123!",
        "full_name": "Priya Sharma",
        "phone": "+919876543210",
        "preferred_language": "hi"
    }
    res = await client.post("/api/v1/auth/register", json=register_payload)
    assert res.status_code == 201, res.text
    data = res.json()
    assert "access_token" in data
    assert "refresh_token" in data
    assert data["user"]["email"] == "priya.sharma@example.com"
    assert data["user"]["preferred_language"] == "hi"

    # 2. Duplicate registration should fail
    dup_res = await client.post("/api/v1/auth/register", json=register_payload)
    assert dup_res.status_code == 400
    assert "already exists" in dup_res.json()["detail"]

    # 3. Login with correct credentials
    login_res = await client.post("/api/v1/auth/login", json={
        "email": "priya.sharma@example.com",
        "password": "SecurePassword123!"
    })
    assert login_res.status_code == 200
    login_data = login_res.json()
    assert "access_token" in login_data
    token = login_data["access_token"]

    # 4. Login with incorrect password should fail
    bad_login = await client.post("/api/v1/auth/login", json={
        "email": "priya.sharma@example.com",
        "password": "WrongPassword!"
    })
    assert bad_login.status_code == 401

    # 5. Get personal profile
    me_res = await client.get("/api/v1/profile/me", headers={"Authorization": f"Bearer {token}"})
    assert me_res.status_code == 200
    assert me_res.json()["email"] == "priya.sharma@example.com"
