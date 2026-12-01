import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_profile_update_and_export_and_delete(client: AsyncClient):
    # 1. Register a fresh user
    reg_resp = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "export_unique_user@example.com",
            "password": "SecurePassword123!",
            "full_name": "Export Test User",
            "phone": "+919876543999",
            "preferred_language": "kn"
        }
    )
    assert reg_resp.status_code == 201
    token = reg_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get profile
    me_resp = await client.get("/api/v1/profile/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == "export_unique_user@example.com"
    assert me_resp.json()["preferred_language"] == "kn"

    # 3. Update profile preferences
    upd_resp = await client.put(
        "/api/v1/profile/me",
        headers=headers,
        json={
            "full_name": "Updated Export User",
            "preferred_language": "hi",
            "timezone": "Asia/Kolkata",
            "notification_preferences": '{"email": true, "sms": true}'
        }
    )
    assert upd_resp.status_code == 200
    assert upd_resp.json()["full_name"] == "Updated Export User"
    assert upd_resp.json()["preferred_language"] == "hi"

    # 4. Add a contact with organization and language
    contact_resp = await client.post(
        "/api/v1/contacts",
        headers=headers,
        json={
            "name": "Dr. Ramesh",
            "phone": "9876543219",
            "organization": "Apollo Clinics",
            "preferred_language": "hi",
            "relationship_type": "business",
            "notes": "Cardiology consultant"
        }
    )
    assert contact_resp.status_code == 201
    c_data = contact_resp.json()
    assert c_data["organization"] == "Apollo Clinics"
    assert c_data["preferred_language"] == "hi"

    # 5. Test Export endpoint
    export_resp = await client.get("/api/v1/profile/export", headers=headers)
    assert export_resp.status_code == 200
    export_data = export_resp.json()
    assert "export_metadata" in export_data
    assert export_data["profile"]["email"] == "export_unique_user@example.com"
    assert len(export_data["contacts"]) >= 1
    assert export_data["contacts"][0]["name"] == "Dr. Ramesh"
    assert "hashed_password" not in export_data["profile"]

    # 6. Test Change Password: fail with wrong password
    pw_fail = await client.post(
        "/api/v1/profile/change-password",
        headers=headers,
        json={
            "current_password": "WrongPassword999!",
            "new_password": "NewSecurePassword456!"
        }
    )
    assert pw_fail.status_code == 400

    # Test Change Password: succeed with correct password
    pw_ok = await client.post(
        "/api/v1/profile/change-password",
        headers=headers,
        json={
            "current_password": "SecurePassword123!",
            "new_password": "NewSecurePassword456!"
        }
    )
    assert pw_ok.status_code == 200

    # 7. Test Account Delete: fail with wrong password
    del_fail = await client.request(
        "DELETE",
        "/api/v1/profile/me",
        headers=headers,
        json={"password": "WrongPassword!"}
    )
    assert del_fail.status_code == 400

    # Test Account Delete: succeed with correct password
    del_ok = await client.request(
        "DELETE",
        "/api/v1/profile/me",
        headers=headers,
        json={"password": "NewSecurePassword456!"}
    )
    assert del_ok.status_code == 200

    # 8. Try accessing profile again - should be 401 Unauthorized (user is deleted)
    after_del = await client.get("/api/v1/profile/me", headers=headers)
    assert after_del.status_code == 401
