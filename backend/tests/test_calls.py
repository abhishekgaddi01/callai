import pytest
from datetime import datetime, timedelta, timezone
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_call_scheduling_and_metrics(client: AsyncClient):
    # 1. Register User
    reg = await client.post("/api/v1/auth/register", json={
        "email": "caller.test@example.com",
        "password": "Password123!",
        "full_name": "Call Tester",
        "preferred_language": "en"
    })
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. Check metrics initially: MUST be zero (no fake data)
    metrics_initial = await client.get("/api/v1/calls/metrics", headers=headers)
    assert metrics_initial.status_code == 200
    m_data = metrics_initial.json()
    assert m_data["total_calls"] == 0
    assert m_data["scheduled_pending"] == 0
    assert m_data["success_rate_percent"] == 0.0

    # 3. Create a contact
    c_res = await client.post("/api/v1/contacts", headers=headers, json={
        "name": "Dr. Ananya",
        "phone": "+919123456789"
    })
    contact_id = c_res.json()["id"]

    # 4. Schedule a call for tomorrow
    future_time = (datetime.now(timezone.utc) + timedelta(days=1)).isoformat()
    sched_res = await client.post("/api/v1/calls/schedule", headers=headers, json={
        "contact_id": contact_id,
        "scheduled_time": future_time,
        "language": "en",
        "voice_identifier": "alloy"
    })
    assert sched_res.status_code == 201
    schedule_id = sched_res.json()["id"]
    assert sched_res.json()["status"] == "SCHEDULED"

    # 5. Prevent duplicate scheduling at exact same time
    dup_sched = await client.post("/api/v1/calls/schedule", headers=headers, json={
        "contact_id": contact_id,
        "scheduled_time": future_time,
        "language": "en",
        "voice_identifier": "alloy"
    })
    assert dup_sched.status_code == 400
    assert "already scheduled" in dup_sched.json()["detail"]

    # 6. Verify metrics now reflect 1 pending scheduled call
    metrics_updated = await client.get("/api/v1/calls/metrics", headers=headers)
    assert metrics_updated.json()["scheduled_pending"] == 1

    # 7. Cancel schedule
    cancel_res = await client.delete(f"/api/v1/calls/schedules/{schedule_id}", headers=headers)
    assert cancel_res.status_code == 200
    
    # 8. Verify status is CANCELLED
    sched_list = await client.get("/api/v1/calls/schedules", headers=headers)
    assert sched_list.json()[0]["status"] == "CANCELLED"
