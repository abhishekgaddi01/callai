import pytest
from httpx import AsyncClient
from datetime import datetime, timezone, timedelta

@pytest.mark.asyncio
async def test_new_user_dashboard_zero_counts(client: AsyncClient):
    """
    STRICT REQUIREMENT:
    For a brand new registered user, the dashboard must return zero counts
    and clean empty lists for upcoming calls, contacts, and recent activities.
    No fake records or mock contacts.
    """
    # 1. Register new user
    reg_res = await client.post("/api/v1/auth/register", json={
        "email": "fresh.user@callmate.ai",
        "password": "StrongPassword123!",
        "full_name": "Fresh User",
        "phone": "+919811122233",
        "preferred_language": "en"
    })
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Get dashboard overview
    dash_res = await client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash_res.status_code == 200
    data = dash_res.json()

    # 3. Verify statistics are strictly zero
    stats = data["statistics"]
    assert stats["total_contacts"] == 0
    assert stats["upcoming_calls"] == 0
    assert stats["completed_calls"] == 0
    assert stats["failed_calls"] == 0
    assert stats["total_calls"] == 0
    assert stats["success_rate_percent"] == 0.0
    assert stats["total_duration_minutes"] == 0.0

    # 4. Verify empty collections
    assert data["upcoming_calls"] == []
    assert data["recent_contacts"] == []
    assert data["recent_activity"] == []

    # 5. Verify voice summary
    voice = data["voice_summary"]
    assert voice["total_audio_assets"] == 0
    assert voice["has_voice_assets"] is False
    assert voice["preferred_voice"] == "alloy"

@pytest.mark.asyncio
async def test_dashboard_with_contacts_and_schedules(client: AsyncClient):
    """
    Verify that real database records created by the user update the dashboard
    statistics, upcoming calls (with masked phone numbers), recent activity,
    and recent contacts correctly.
    """
    # 1. Register user
    reg_res = await client.post("/api/v1/auth/register", json={
        "email": "kavita.patel@callmate.ai",
        "password": "StrongPassword123!",
        "full_name": "Kavita Patel",
        "phone": "+919822233344",
        "preferred_language": "kn"
    })
    assert reg_res.status_code == 201
    token = reg_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Add two contacts
    c1_res = await client.post("/api/v1/contacts", headers=headers, json={
        "name": "Anil Rao",
        "phone": "9876543210",
        "relationship_type": "family",
        "preferred_language": "kn"
    })
    assert c1_res.status_code == 201
    c1_id = c1_res.json()["id"]

    c2_res = await client.post("/api/v1/contacts", headers=headers, json={
        "name": "Dr. Suresh Sharma",
        "phone": "9123456789",
        "relationship_type": "business",
        "preferred_language": "en"
    })
    assert c2_res.status_code == 201

    # 3. Create a message
    msg_res = await client.post("/api/v1/messages", headers=headers, json={
        "title": "Appointment Reminder",
        "content": "Namaste Anil, this is a reminder for your dental checkup tomorrow.",
        "language": "kn",
        "tone": "polite"
    })
    assert msg_res.status_code == 201
    msg_id = msg_res.json()["id"]

    # 4. Schedule a call for tomorrow
    future_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    sched_res = await client.post("/api/v1/calls/schedule", headers=headers, json={
        "contact_id": c1_id,
        "message_id": msg_id,
        "scheduled_time": future_time,
        "language": "kn",
        "voice_identifier": "kannada_female"
    })
    assert sched_res.status_code == 201
    schedule_id = sched_res.json()["id"]

    # 5. Fetch dashboard overview
    dash_res = await client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash_res.status_code == 200
    dash_data = dash_res.json()

    # Verify counts
    assert dash_data["statistics"]["total_contacts"] == 2
    assert dash_data["statistics"]["upcoming_calls"] == 1

    # Verify upcoming calls list and phone masking
    assert len(dash_data["upcoming_calls"]) == 1
    call = dash_data["upcoming_calls"][0]
    assert call["contact_name"] == "Anil Rao"
    assert "***" in call["contact_phone_masked"]
    assert call["language"] == "kn"
    assert call["can_cancel"] is True

    # Verify recent contacts
    assert len(dash_data["recent_contacts"]) == 2
    contact_names = [c["name"] for c in dash_data["recent_contacts"]]
    assert "Anil Rao" in contact_names
    assert "Dr. Suresh Sharma" in contact_names

    # Verify recent activities include contact added, message created, call scheduled
    activities = dash_data["recent_activity"]
    act_types = [a["activity_type"] for a in activities]
    assert "CALL_SCHEDULED" in act_types
    assert "CONTACT_ADDED" in act_types
    assert "MESSAGE_CREATED" in act_types

    # 6. Test sub-endpoints
    stats_res = await client.get("/api/v1/dashboard/statistics", headers=headers)
    assert stats_res.status_code == 200
    assert stats_res.json()["total_contacts"] == 2

    upcoming_res = await client.get("/api/v1/dashboard/upcoming-calls", headers=headers)
    assert upcoming_res.status_code == 200
    assert len(upcoming_res.json()) == 1

    recent_contacts_res = await client.get("/api/v1/contacts/recent", headers=headers)
    assert recent_contacts_res.status_code == 200
    assert len(recent_contacts_res.json()) == 2

    # 7. Cancel the call schedule and verify dashboard reflects cancellation
    del_res = await client.delete(f"/api/v1/calls/schedules/{schedule_id}", headers=headers)
    assert del_res.status_code == 200

    dash_after_cancel = await client.get("/api/v1/dashboard/overview", headers=headers)
    assert dash_after_cancel.status_code == 200
    assert dash_after_cancel.json()["statistics"]["upcoming_calls"] == 0
    assert dash_after_cancel.json()["upcoming_calls"] == []
    cancel_acts = [a["activity_type"] for a in dash_after_cancel.json()["recent_activity"]]
    assert "CALL_CANCELLED" in cancel_acts

@pytest.mark.asyncio
async def test_dashboard_user_isolation(client: AsyncClient):
    """
    CRITICAL SECURITY CHECK:
    User B must never see User A's contacts, scheduled calls, or recent activities.
    """
    # 1. User A registers and creates a contact and scheduled call
    res_a = await client.post("/api/v1/auth/register", json={
        "email": "user.a@callmate.ai",
        "password": "Password123!",
        "full_name": "User Alpha",
        "phone": "+919900011122"
    })
    token_a = res_a.json()["access_token"]
    headers_a = {"Authorization": f"Bearer {token_a}"}

    c_res = await client.post("/api/v1/contacts", headers=headers_a, json={
        "name": "Confidential Alpha Contact",
        "phone": "9988776655"
    })
    assert c_res.status_code == 201

    # 2. User B registers
    res_b = await client.post("/api/v1/auth/register", json={
        "email": "user.b@callmate.ai",
        "password": "Password123!",
        "full_name": "User Beta",
        "phone": "+919900033344"
    })
    token_b = res_b.json()["access_token"]
    headers_b = {"Authorization": f"Bearer {token_b}"}

    # 3. User B views dashboard
    dash_b = await client.get("/api/v1/dashboard/overview", headers=headers_b)
    assert dash_b.status_code == 200
    data_b = dash_b.json()

    # User B must have 0 contacts and 0 calls
    assert data_b["statistics"]["total_contacts"] == 0
    assert data_b["statistics"]["upcoming_calls"] == 0
    assert len(data_b["recent_contacts"]) == 0
    assert len(data_b["upcoming_calls"]) == 0
    assert len(data_b["recent_activity"]) == 0

