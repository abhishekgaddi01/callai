import pytest
from httpx import AsyncClient

@pytest.mark.asyncio
async def test_ai_message_writing_multilingual(client: AsyncClient):
    # 1. Register User
    reg = await client.post("/api/v1/auth/register", json={
        "email": "writer.test@example.com",
        "password": "Password123!",
        "full_name": "Writer Tester"
    })
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 2. AI suggestion in Kannada
    kn_res = await client.post("/api/v1/messages/ai-suggest", headers=headers, json={
        "intent_description": "Reminder for tomorrow 10am meeting",
        "target_language": "kn",
        "tone": "polite",
        "recipient_name": "Suresh"
    })
    assert kn_res.status_code == 200
    kn_data = kn_res.json()
    assert kn_data["language"] == "kn"
    assert "ನಮಸ್ಕಾರ" in kn_data["suggested_content"] or "ಹಲೋ" in kn_data["suggested_content"]
    assert kn_data["character_count"] > 0

    # 3. AI suggestion in Hindi
    hi_res = await client.post("/api/v1/messages/ai-suggest", headers=headers, json={
        "intent_description": "Urgent update on order delivery",
        "target_language": "hi",
        "tone": "urgent",
        "recipient_name": "Rajesh"
    })
    assert hi_res.status_code == 200
    hi_data = hi_res.json()
    assert hi_data["language"] == "hi"
    assert "नमस्ते" in hi_data["suggested_content"]

    # 4. Save message template
    save_res = await client.post("/api/v1/messages", headers=headers, json={
        "title": "Meeting Reminder",
        "content": kn_data["suggested_content"],
        "language": "kn",
        "tone": "polite",
        "is_ai_generated": True,
        "is_approved_by_user": True
    })
    assert save_res.status_code == 201
    assert save_res.json()["is_approved_by_user"] is True
