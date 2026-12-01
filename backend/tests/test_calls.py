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

    # 9. Test Live Call Completion and Automatic Transcript Logging
    live_res = await client.post("/api/v1/calls/live-complete", headers=headers, json={
        "contact_id": contact_id,
        "recipient_phone": "+919123456789",
        "duration_seconds": 32.5,
        "transcript": "Caller: I would like to book a consultation for tomorrow. Assistant: Confirmed.",
        "status": "COMPLETED"
    })
    assert live_res.status_code == 201
    live_data = live_res.json()
    assert live_data["recipient_phone"] == "+919123456789"
    assert live_data["duration_seconds"] == 32.5
    assert live_data["status"] == "COMPLETED"
    assert "Caller" in live_data["transcript"]
    assert live_data["summary"] is not None

    # 10. Check call history contains this live completed call
    history_res = await client.get("/api/v1/calls/history", headers=headers)
    assert history_res.status_code == 200
    assert len(history_res.json()) >= 1
    assert history_res.json()[0]["id"] == live_data["id"]

    # 11. Check updated metrics reflect 1 completed call with duration
    metrics_final = await client.get("/api/v1/calls/metrics", headers=headers)
    m_final = metrics_final.json()
    assert m_final["completed_calls"] == 1
    assert m_final["total_calls"] == 1
    assert m_final["success_rate_percent"] == 100.0
    assert m_final["total_duration_minutes"] > 0

    # 12. Test Comprehensive Call Detail Endpoint
    detail_res = await client.get(f"/api/v1/calls/history/{live_data['id']}", headers=headers)
    assert detail_res.status_code == 200
    detail_data = detail_res.json()
    assert detail_data["id"] == live_data["id"]
    assert detail_data["duration_seconds"] == 32.5
    assert detail_data["status"] == "COMPLETED"

    # 13. Test Call History CSV Export
    export_res = await client.get("/api/v1/calls/export-history", headers=headers)
    assert export_res.status_code == 200
    assert export_res.headers["content-type"].startswith("text/csv")
    assert "Call ID" in export_res.text
    assert "+919123456789" in export_res.text

    # 14. Test Reschedule Scheduled Call
    new_future_time = (datetime.now(timezone.utc) + timedelta(days=2)).isoformat()
    resched_res = await client.post(
        f"/api/v1/calls/schedules/{schedule_id}/reschedule",
        headers=headers,
        json={
            "scheduled_time": new_future_time,
            "timezone": "Asia/Kolkata",
            "reason": "Client requested postponement"
        }
    )
    assert resched_res.status_code == 200
    resched_data = resched_res.json()
    assert resched_data["status"] == "SCHEDULED"
    assert resched_data["timezone"] == "Asia/Kolkata"

    # 15. Test Telephony Webhook Callback
    webhook_res = await client.post(
        "/api/v1/webhooks/telephony/callback",
        json={
            "schedule_id": schedule_id,
            "CallSid": "CA_test_telephony_sid_9988",
            "CallStatus": "completed",
            "CallDuration": "45"
        }
    )
    assert webhook_res.status_code == 200
    wh_data = webhook_res.json()
    assert wh_data["status"] == "processed"
    assert wh_data["raw_status"] == "COMPLETED"
