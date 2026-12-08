import pytest
from httpx import AsyncClient


@pytest.mark.asyncio
async def test_assistant_chat_multilingual_and_isolation(client: AsyncClient):
    reg_a = await client.post("/api/v1/auth/register", json={
        "email": "assistant.a@callmate.ai",
        "password": "StrongPassword123!",
        "full_name": "Ananya Rao",
        "phone": "+919800000101",
        "preferred_language": "kn",
    })
    assert reg_a.status_code == 201
    headers_a = {"Authorization": f"Bearer {reg_a.json()['access_token']}"}

    reg_b = await client.post("/api/v1/auth/register", json={
        "email": "assistant.b@callmate.ai",
        "password": "StrongPassword123!",
        "full_name": "Rohit Verma",
        "phone": "+919800000102",
        "preferred_language": "hi",
    })
    assert reg_b.status_code == 201
    headers_b = {"Authorization": f"Bearer {reg_b.json()['access_token']}"}

    # English chat + memory suggestion candidate (not auto-saved)
    chat_en = await client.post("/api/v1/assistant/chat", headers=headers_a, json={
        "message": "Remember that I prefer polite morning calls after 9 AM",
        "language": "en",
        "voice_mode": False,
    })
    assert chat_en.status_code == 200
    data_en = chat_en.json()
    conv_id = data_en["conversation_id"]
    assert data_en["response_status"] == "completed"
    assert data_en["suggested_memory"] is not None
    assert "polite morning calls" in data_en["suggested_memory"]["content"].lower()

    # Memory must NOT have been auto-stored without confirmation
    mem_check = await client.get("/api/v1/memories", headers=headers_a)
    assert mem_check.status_code == 200
    assert mem_check.json()["memories"] == []
    assert mem_check.json()["preferences"]["auto_store_transcripts"] is False

    # Hindi and Kannada turns in the same conversation
    chat_hi = await client.post("/api/v1/assistant/chat", headers=headers_a, json={
        "conversation_id": conv_id,
        "message": "मेरे आगामी कॉल बताएं",
        "language": "hi",
        "voice_mode": True,
        "voice_used": "hindi_male",
    })
    assert chat_hi.status_code == 200
    assert chat_hi.json()["assistant_message"]["language"] == "hi"

    chat_kn = await client.post("/api/v1/assistant/chat", headers=headers_a, json={
        "conversation_id": conv_id,
        "message": "ಮುಂದಿನ ಕರೆ ಸಂದೇಶ ತಯಾರಿಸಿ",
        "language": "kn",
        "voice_mode": True,
        "voice_used": "kannada_female",
    })
    assert chat_kn.status_code == 200
    assert chat_kn.json()["assistant_message"]["language"] == "kn"

    # History contains all 6 messages (3 user + 3 assistant)
    msgs_res = await client.get(f"/api/v1/assistant/conversations/{conv_id}/messages", headers=headers_a)
    assert msgs_res.status_code == 200
    assert len(msgs_res.json()) == 6

    # User B cannot read or delete User A's conversation
    forbidden_get = await client.get(f"/api/v1/assistant/conversations/{conv_id}/messages", headers=headers_b)
    assert forbidden_get.status_code == 404
    forbidden_del = await client.delete(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_b)
    assert forbidden_del.status_code == 404

    # User A can delete conversation
    del_res = await client.delete(f"/api/v1/assistant/conversations/{conv_id}", headers=headers_a)
    assert del_res.status_code == 204


@pytest.mark.asyncio
async def test_personal_memory_explicit_approval_and_transcript_privacy(client: AsyncClient):
    reg = await client.post("/api/v1/auth/register", json={
        "email": "memory.user@callmate.ai",
        "password": "StrongPassword123!",
        "full_name": "Meera Nair",
        "phone": "+919800000201",
        "preferred_language": "en",
    })
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Completing a live call must NOT auto-store its private transcript in Personal AI Memory
    live_res = await client.post("/api/v1/calls/live-complete", headers=headers, json={
        "recipient_phone": "+919876543210",
        "duration_seconds": 45,
        "transcript": "Private medical discussion transcript that must stay out of memory.",
        "summary": "Private call completed.",
        "status": "COMPLETED",
    })
    assert live_res.status_code == 201

    mem_after_call = await client.get("/api/v1/memories", headers=headers)
    assert mem_after_call.status_code == 200
    assert mem_after_call.json()["memories"] == []
    assert mem_after_call.json()["preferences"]["auto_store_transcripts"] is False

    # Reject creation without explicit_confirmation=True
    rejected = await client.post("/api/v1/memories", headers=headers, json={
        "category": "preference",
        "title": "Preferred Call Window",
        "content": "Schedule personal calls between 10 AM and 6 PM IST",
        "language": "en",
        "source": "manual",
        "explicit_confirmation": False,
    })
    assert rejected.status_code == 400

    # Approve memory explicitly
    created = await client.post("/api/v1/memories", headers=headers, json={
        "category": "preference",
        "title": "Preferred Call Window",
        "content": "Schedule personal calls between 10 AM and 6 PM IST",
        "language": "en",
        "source": "manual",
        "explicit_confirmation": True,
    })
    assert created.status_code == 201
    mem_id = created.json()["id"]

    listed = await client.get("/api/v1/memories", headers=headers)
    assert listed.status_code == 200
    assert len(listed.json()["memories"]) == 1

    deleted = await client.delete(f"/api/v1/memories/{mem_id}", headers=headers)
    assert deleted.status_code == 204

    listed_after = await client.get("/api/v1/memories", headers=headers)
    assert listed_after.json()["memories"] == []


@pytest.mark.asyncio
async def test_communications_send_confirmation_and_delivery_status(client: AsyncClient):
    reg = await client.post("/api/v1/auth/register", json={
        "email": "comm.user@callmate.ai",
        "password": "StrongPassword123!",
        "full_name": "Vikram Desai",
        "phone": "+919800000301",
        "preferred_language": "hi",
    })
    assert reg.status_code == 201
    headers = {"Authorization": f"Bearer {reg.json()['access_token']}"}

    # Add contact
    c_res = await client.post("/api/v1/contacts", headers=headers, json={
        "name": "Priya Sharma",
        "phone": "9876500011",
        "email": "priya@example.com",
        "preferred_language": "hi",
    })
    assert c_res.status_code == 201
    contact_id = c_res.json()["id"]

    # Reject without explicit confirmation
    unconfirmed = await client.post("/api/v1/communications/send", headers=headers, json={
        "channel": "SMS",
        "contact_id": contact_id,
        "content": "Namaste Priya, follow up reminder.",
        "confirmed": False,
    })
    assert unconfirmed.status_code == 400

    # Confirmed SMS + Email (logged cleanly in dev when SMTP/Twilio unconfigured)
    sms_res = await client.post("/api/v1/communications/send", headers=headers, json={
        "channel": "SMS",
        "contact_id": contact_id,
        "content": "Namaste Priya, reminding you about our 4 PM meeting.",
        "language": "hi",
        "confirmed": True,
    })
    assert sms_res.status_code == 201
    assert sms_res.json()["channel"] == "SMS"
    assert sms_res.json()["status"] in ("SENT", "LOGGED_DEV")

    email_res = await client.post("/api/v1/communications/send", headers=headers, json={
        "channel": "EMAIL",
        "contact_id": contact_id,
        "subject": "Meeting Reminder",
        "content": "Hello Priya, confirming our meeting today at 4 PM IST.",
        "language": "en",
        "confirmed": True,
    })
    assert email_res.status_code == 201
    assert email_res.json()["channel"] == "EMAIL"

    list_res = await client.get("/api/v1/communications/deliveries", headers=headers)
    assert list_res.status_code == 200
    body = list_res.json()
    assert body["summary"]["total"] == 2
    assert body["summary"]["sms_count"] == 1
    assert body["summary"]["email_count"] == 1

    # Dashboard notifications reflects the deliveries
    notif_res = await client.get("/api/v1/dashboard/notifications", headers=headers)
    assert notif_res.status_code == 200
    categories = [n["category"] for n in notif_res.json()]
    assert "DELIVERY" in categories
