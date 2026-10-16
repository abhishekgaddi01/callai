import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_contacts_isolation_and_indian_phone_normalization(client: AsyncClient):
    # 1. Register User A
    reg_a = await client.post("/api/v1/auth/register", json={
        "email": "user.a@example.com",
        "password": "Password123!",
        "full_name": "User Alpha",
        "preferred_language": "en"
    })
    token_a = reg_a.json()["access_token"]

    # 2. Register User B
    reg_b = await client.post("/api/v1/auth/register", json={
        "email": "user.b@example.com",
        "password": "Password123!",
        "full_name": "User Beta",
        "preferred_language": "kn"
    })
    token_b = reg_b.json()["access_token"]

    # 3. User A creates contact with 10-digit Indian phone (9845012345)
    contact_res = await client.post(
        "/api/v1/contacts",
        headers={"Authorization": f"Bearer {token_a}"},
        json={
            "name": "Ramesh Kumar",
            "phone": "9845012345", # Raw 10 digits
            "relationship_type": "family",
            "notes": "Elder brother"
        }
    )
    assert contact_res.status_code == 201
    contact_data = contact_res.json()
    # Verify phone was normalized to E.164 +919845012345
    assert contact_data["phone"] == "+919845012345"
    contact_id = contact_data["id"]

    # 4. Strict isolation: User B attempting to view User A's contact MUST get 404
    b_view = await client.get(
        f"/api/v1/contacts/{contact_id}",
        headers={"Authorization": f"Bearer {token_b}"}
    )
    assert b_view.status_code == 404

    # 5. User B's contact list MUST be empty
    b_list = await client.get("/api/v1/contacts", headers={"Authorization": f"Bearer {token_b}"})
    assert len(b_list.json()) == 0

    # 6. User A's contact list MUST contain the contact
    a_list = await client.get("/api/v1/contacts", headers={"Authorization": f"Bearer {token_a}"})
    assert len(a_list.json()) == 1
