from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import httpx
import pytest
from httpx import AsyncClient
from sqlalchemy import select
from twilio.request_validator import RequestValidator

from backend.app.core.config import Settings, settings
from backend.app.core.rate_limit import SlidingWindowRateLimiter
from backend.app.core.security import verify_twilio_signature
from backend.tests.conftest import TestSessionLocal
from backend.app.models.automation import AutomationRule
from backend.app.models.call import CallLog, CallSchedule, CallStatus
from backend.app.models.communication_delivery import CommunicationDelivery
from backend.app.models.contact import Contact
from backend.app.services.ai_service import AIService
from backend.app.services.intent_service import IntentService
from backend.app.services.telephony_service import TelephonyService
from backend.app.worker.automation_worker import (
    compute_next_run_at,
    is_within_calling_window,
    process_due_automations,
    recover_stale_jobs,
    resolve_timezone,
)


def _safe_zone_for_test(tz_name: str):
    return resolve_timezone(tz_name)


async def _register_and_headers(client: AsyncClient, email: str, phone: str, name: str = "Test User"):
    res = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "password": "StrongPassword123!",
            "full_name": name,
            "phone": phone,
            "preferred_language": "en",
        },
    )
    assert res.status_code == 201, res.text
    token = res.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}, res.json()["user"]["id"]


@pytest.mark.asyncio
async def test_intent_classification_multilingual():
    en_call = IntentService.classify("Call Priya at +919876543210 right now", "en")
    assert en_call.intent == "OUTBOUND_CALL"
    assert en_call.requires_confirmation is True
    assert en_call.entities["phone"] == "+919876543210"

    hi_mem = IntentService.classify("कृपया याद रखना कि मुझे सुबह 10 बजे कॉल पसंद है", "hi")
    assert hi_mem.intent == "SAVE_MEMORY"
    assert hi_mem.language == "hi"
    assert hi_mem.requires_confirmation is True

    kn_auto = IntentService.classify("ಪ್ರತಿದಿನ ಬೆಳಗ್ಗೆ ರಾಹುಲ್ ಗೆ ಕರೆ ಮಾಡು", "kn")
    assert kn_auto.intent == "CREATE_AUTOMATION"
    assert kn_auto.language == "kn"
    assert kn_auto.requires_confirmation is True


@pytest.mark.asyncio
async def test_ai_provider_diagnostics_quota_classification_and_sanitization(client: AsyncClient, monkeypatch):
    headers, _ = await _register_and_headers(client, "teamb.ai@callmate.ai", "+919811100001")

    # Settings sanitization strips quotes & spaces around API keys
    sanitized = Settings(OPENAI_API_KEY='  "sk-test-secret-123"  ', OPENAI_ORG_ID="  org_abc  ")
    assert sanitized.OPENAI_API_KEY == "sk-test-secret-123"
    assert sanitized.OPENAI_ORG_ID == "org_abc"

    # Simulated 429 insufficient_quota response from OpenAI
    orig_post = httpx.AsyncClient.post

    async def mock_post(self, url, *args, **kwargs):
        if "api.openai.com" in str(url):
            return httpx.Response(
                429,
                json={
                    "error": {
                        "message": "You exceeded your current quota with key sk-abcdef1234567890",
                        "type": "insufficient_quota",
                        "code": "insufficient_quota",
                    }
                },
            )
        return await orig_post(self, url, *args, **kwargs)

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-test-dummy-key-123456")
    monkeypatch.setattr(settings, "GEMINI_API_KEY", None)
    monkeypatch.setattr(httpx.AsyncClient, "post", mock_post)

    res = await client.post(
        "/api/v1/assistant/chat",
        headers=headers,
        json={"message": "What upcoming calls do I have?", "language": "en"},
    )
    assert res.status_code == 200
    assert res.json()["provider_used"] == "deterministic_fallback"

    health = await client.get("/api/v1/assistant/health", headers=headers)
    assert health.status_code == 200
    hdata = health.json()
    assert hdata["openai_configured"] is True
    assert hdata["last_diagnostic"]["status"] == "insufficient_quota"
    assert "sk-abcdef" not in (hdata["last_diagnostic"].get("detail") or "")


@pytest.mark.asyncio
async def test_voice_stt_and_tts_never_fake_provider_success(client: AsyncClient, monkeypatch):
    headers, _ = await _register_and_headers(client, "teamb.voice@callmate.ai", "+919811100002")
    monkeypatch.setattr(settings, "OPENAI_API_KEY", None)

    stt_unconf = await client.post(
        "/api/v1/audio/transcribe",
        headers=headers,
        files={"file": ("clip.webm", b"fake-webm-bytes", "audio/webm")},
    )
    assert stt_unconf.status_code == 503
    assert stt_unconf.json()["detail"]["code"] == "stt_unconfigured"

    tts_unconf = await client.post(
        "/api/v1/audio/synthesize",
        headers=headers,
        json={"text": "Namaskara! This is a reminder.", "language": "kn"},
    )
    assert tts_unconf.status_code == 503
    assert tts_unconf.json()["detail"]["code"] == "tts_unconfigured"

    # Mock working Whisper + TTS endpoints
    orig_post = httpx.AsyncClient.post

    async def mock_voice_post(self, url, *args, **kwargs):
        if "/audio/transcriptions" in str(url):
            return httpx.Response(200, json={"text": "Call Kavya tomorrow", "language": "en", "duration": 2.1})
        if "/audio/speech" in str(url):
            return httpx.Response(200, content=b"ID3-MP3-MOCK-BYTES")
        if "api.openai.com" in str(url):
            raise AssertionError(f"Unexpected OpenAI URL: {url}")
        return await orig_post(self, url, *args, **kwargs)

    monkeypatch.setattr(settings, "OPENAI_API_KEY", "sk-test-working")
    monkeypatch.setattr(httpx.AsyncClient, "post", mock_voice_post)

    stt_ok = await client.post(
        "/api/v1/audio/transcribe",
        headers=headers,
        files={"file": ("clip.wav", b"RIFFDATA", "audio/wav")},
        data={"language": "en"},
    )
    assert stt_ok.status_code == 200
    assert stt_ok.json()["text"] == "Call Kavya tomorrow"

    tts_ok = await client.post(
        "/api/v1/audio/synthesize",
        headers=headers,
        json={"text": "Namaskara! Testing voice synthesis.", "language": "kn", "voice": "kannada_female"},
    )
    assert tts_ok.status_code == 200
    assert tts_ok.json()["voice_used"] == "shimmer"
    assert tts_ok.json()["stream_url"].startswith("/api/v1/audio/")


@pytest.mark.asyncio
async def test_twilio_inbound_signature_outbound_and_summary(client: AsyncClient, monkeypatch):
    headers, user_id = await _register_and_headers(client, "teamb.twilio@callmate.ai", "+919811100003")

    # Contact needed for inbound caller routing
    c_res = await client.post(
        "/api/v1/contacts",
        headers=headers,
        json={"name": "Arjun Mehta", "phone": "+919876500111", "preferred_language": "hi"},
    )
    assert c_res.status_code == 201

    # When TELEPHONY_PROVIDER=twilio without credentials, fail honestly (no fake mock)
    monkeypatch.setattr(settings, "TELEPHONY_PROVIDER", "twilio")
    monkeypatch.setattr(settings, "TELEPHONY_ACCOUNT_SID", None)
    monkeypatch.setattr(settings, "TWILIO_ACCOUNT_SID", None)
    failed_twilio = await TelephonyService.initiate_call("+919876500111", "Hello")
    assert failed_twilio["success"] is False
    assert failed_twilio["status"] == "FAILED"

    # Reset back to mock for dev outbound call test
    monkeypatch.setattr(settings, "TELEPHONY_PROVIDER", "mock")

    # TwiML response check
    twiml = await client.get("/api/v1/webhooks/twilio/twiml?msg=Test%20Reminder&lang=hi")
    assert twiml.status_code == 200
    assert 'language="hi-IN"' in twiml.text

    # Invalid Twilio signature must return 401
    monkeypatch.setattr(settings, "TELEPHONY_AUTH_TOKEN", "twilio_secret_token_123")
    bad_sig = await client.post(
        "/api/v1/webhooks/twilio/inbound",
        headers={"X-Twilio-Signature": "bad_sig"},
        data={"CallSid": "CA_IN_01", "From": "+919876500111"},
    )
    assert bad_sig.status_code == 401

    # Valid Twilio signature succeeds & routes caller to owning user + Hindi TwiML
    url = f"{str(client.base_url).rstrip('/')}/api/v1/webhooks/twilio/inbound"
    params = {"CallSid": "CA_IN_01", "From": "+919876500111", "SpeechResult": "Please confirm meeting tomorrow at 10 AM."}
    valid_sig = RequestValidator("twilio_secret_token_123").compute_signature(url, params)
    assert verify_twilio_signature(url, params, valid_sig, "twilio_secret_token_123") is True

    inbound_ok = await client.post(
        "/api/v1/webhooks/twilio/inbound",
        headers={"X-Twilio-Signature": valid_sig},
        data=params,
    )
    assert inbound_ok.status_code == 200
    assert "application/xml" in inbound_ok.headers["content-type"]

    async with TestSessionLocal() as db:
        res = await db.execute(select(CallLog).where(CallLog.telephony_call_sid == "CA_IN_01"))
        log = res.scalars().first()
        assert log is not None
        assert log.user_id == user_id
        assert log.status == CallStatus.COMPLETED
        assert "HI" in (log.summary or "")

    # Outbound call blocked when OUTBOUND_CALL consent is revoked
    grant_call = await client.post(
        "/api/v1/consent",
        headers=headers,
        json={"consent_type": "OUTBOUND_CALL"},
    )
    assert grant_call.status_code == 201
    revoke_call = await client.post(f"/api/v1/consent/{grant_call.json()['id']}/revoke", headers=headers)
    assert revoke_call.status_code == 200

    blocked_call = await client.post(
        "/api/v1/calls/outbound",
        headers=headers,
        json={"phone_number": "+919876500111", "custom_message": "Hello", "confirmed": True},
    )
    assert blocked_call.status_code == 403


@pytest.mark.asyncio
async def test_messaging_deduplication_retry_and_consent(client: AsyncClient):
    headers, _ = await _register_and_headers(client, "teamb.msg@callmate.ai", "+919811100004")

    # Idempotency prevents duplicate writes
    idem_key = "sms-unique-001"
    r1 = await client.post(
        "/api/v1/communications/send",
        headers=headers,
        json={
            "channel": "SMS",
            "recipient": "+919900112233",
            "content": "Meeting confirmed at 4 PM",
            "language": "en",
            "idempotency_key": idem_key,
            "confirmed": True,
        },
    )
    assert r1.status_code == 201
    r2 = await client.post(
        "/api/v1/communications/send",
        headers=headers,
        json={
            "channel": "SMS",
            "recipient": "+919900112233",
            "content": "Meeting confirmed at 4 PM",
            "language": "en",
            "idempotency_key": idem_key,
            "confirmed": True,
        },
    )
    assert r2.status_code == 201
    assert r2.json()["id"] == r1.json()["id"]

    # Retry on LOGGED_DEV / FAILED increments retry_count safely
    retry_res = await client.post(f"/api/v1/communications/deliveries/{r1.json()['id']}/retry", headers=headers)
    assert retry_res.status_code == 200
    assert retry_res.json()["retry_count"] == 1

    # Retrying an already SENT record is blocked (409) to prevent duplicates
    async with TestSessionLocal() as db:
        d_res = await db.execute(select(CommunicationDelivery).where(CommunicationDelivery.id == r1.json()["id"]))
        rec = d_res.scalars().first()
        rec.status = "SENT"
        await db.commit()

    dup_retry = await client.post(f"/api/v1/communications/deliveries/{r1.json()['id']}/retry", headers=headers)
    assert dup_retry.status_code == 409

    # Consent revocation blocks SMS dispatch
    c_grant = await client.post("/api/v1/consent", headers=headers, json={"consent_type": "SMS_DISPATCH"})
    await client.post(f"/api/v1/consent/{c_grant.json()['id']}/revoke", headers=headers)
    blocked_sms = await client.post(
        "/api/v1/communications/send",
        headers=headers,
        json={"channel": "SMS", "recipient": "+919900112233", "content": "Blocked SMS", "confirmed": True},
    )
    assert blocked_sms.status_code == 403


@pytest.mark.asyncio
async def test_memory_revoked_consent_and_pending_action_confirm_isolation(client: AsyncClient):
    headers_a, user_a_id = await _register_and_headers(client, "teamb.act.a@callmate.ai", "+919811100005")
    headers_b, _ = await _register_and_headers(client, "teamb.act.b@callmate.ai", "+919811100006")

    # Chat stages PENDING_CONFIRMATION without executing side effect automatically
    chat_res = await client.post(
        "/api/v1/assistant/chat",
        headers=headers_a,
        json={"message": "Call +919812345678 tomorrow", "language": "en"},
    )
    assert chat_res.status_code == 200
    pending = chat_res.json()["pending_action"]
    assert pending is not None
    assert pending["status"] == "PENDING_CONFIRMATION"

    # Cross-user confirm attempt is rejected
    cross = await client.post(f"/api/v1/actions/{pending['id']}/confirm", headers=headers_b)
    assert cross.status_code == 404

    # Owner confirms -> executes once
    ok_exec = await client.post(f"/api/v1/actions/{pending['id']}/confirm", headers=headers_a)
    assert ok_exec.status_code == 200
    assert ok_exec.json()["status"] == "EXECUTED"

    # Second confirm attempt rejected (idempotency / single execution)
    reconfirm = await client.post(f"/api/v1/actions/{pending['id']}/confirm", headers=headers_a)
    assert reconfirm.status_code == 409

    # Memory save + revocation blocks retrieval & creation
    mem_create = await client.post(
        "/api/v1/memories",
        headers=headers_a,
        json={
            "category": "preference",
            "title": "Preferred Call Language",
            "content": "Always greet in Kannada first.",
            "language": "kn",
            "explicit_confirmation": True,
        },
    )
    assert mem_create.status_code == 201

    revoke = await client.post("/api/v1/memories/consent/revoke", headers=headers_a)
    assert revoke.status_code == 200
    assert revoke.json()["status"] == "REVOKED"

    list_revoked = await client.get("/api/v1/memories", headers=headers_a)
    assert list_revoked.status_code == 200
    assert list_revoked.json()["consent_status"] == "REVOKED"
    assert list_revoked.json()["memories"] == []

    save_blocked = await client.post(
        "/api/v1/memories",
        headers=headers_a,
        json={
            "category": "preference",
            "title": "Should Fail",
            "content": "Must fail while consent revoked",
            "language": "en",
            "explicit_confirmation": True,
        },
    )
    assert save_blocked.status_code == 403


@pytest.mark.asyncio
async def test_automation_scheduling_timezone_window_idempotency_and_recovery(client: AsyncClient):
    headers, user_id = await _register_and_headers(client, "teamb.auto@callmate.ai", "+919811100007")
    c_res = await client.post(
        "/api/v1/contacts",
        headers=headers,
        json={"name": "Daily Contact", "phone": "+919800112244"},
    )
    contact_id = c_res.json()["id"]

    # Unconfirmed automation remains inactive with PENDING_CONFIRMATION PendingAction
    stage_res = await client.post(
        "/api/v1/automations",
        headers=headers,
        json={
            "title": "Morning Reminder",
            "action_type": "CALL",
            "frequency": "daily",
            "run_time_local": "09:30",
            "timezone": "Asia/Kolkata",
            "calling_window_start": "08:00",
            "calling_window_end": "20:00",
            "contact_id": contact_id,
            "confirmed": False,
        },
    )
    assert stage_res.status_code == 201
    staged = stage_res.json()
    assert staged["status"] == "PENDING_CONFIRMATION"
    assert staged["rule"]["is_confirmed"] is False
    assert staged["rule"]["is_active"] is False

    # Confirm via authorized /actions endpoint
    conf = await client.post(f"/api/v1/actions/{staged['pending_action_id']}/confirm", headers=headers)
    assert conf.status_code == 200

    # Verify weekly & monthly timezone schedule calculations
    ref_utc = datetime(2026, 2, 1, 10, 0, tzinfo=timezone.utc)
    weekly_rule = AutomationRule(
        user_id=user_id,
        title="Weekly",
        action_type="CALL",
        frequency="weekly",
        run_time_local="10:00",
        day_of_week=2,  # Wednesday
        timezone="Asia/Kolkata",
        calling_window_start="08:00",
        calling_window_end="20:00",
    )
    w_next = compute_next_run_at(weekly_rule, after_utc=ref_utc)
    assert w_next.astimezone(_safe_zone_for_test("Asia/Kolkata")).weekday() == 2

    monthly_rule = AutomationRule(
        user_id=user_id,
        title="Monthly Feb clamp",
        action_type="CALL",
        frequency="monthly",
        run_time_local="11:00",
        day_of_month=31,
        timezone="UTC",
        calling_window_start="08:00",
        calling_window_end="20:00",
    )
    m_next = compute_next_run_at(monthly_rule, after_utc=ref_utc)
    assert m_next.month == 2 and m_next.day == 28  # Safely clamped to Feb 28 in non-leap 2026

    # Calling window check outside quiet hours
    inside_dt = datetime(2026, 3, 10, 10, 0, tzinfo=timezone.utc)  # 15:30 IST -> inside 08:00-20:00
    outside_dt = datetime(2026, 3, 10, 18, 0, tzinfo=timezone.utc)  # 23:30 IST -> outside 08:00-20:00
    assert is_within_calling_window(weekly_rule, inside_dt)[0] is True
    assert is_within_calling_window(weekly_rule, outside_dt)[0] is False

    # Worker idempotency & stale INITIATING job recovery
    async with TestSessionLocal() as db:
        r_res = await db.execute(select(AutomationRule).where(AutomationRule.id == staged["rule"]["id"]))
        rule_obj = r_res.scalars().first()
        rule_obj.next_run_at = inside_dt - timedelta(minutes=1)
        await db.commit()

        count1 = await process_due_automations(db, now_utc=inside_dt)
        assert count1 == 1

        # Re-running at identical slot must NOT duplicate execution
        scheds_before = (await db.execute(select(CallSchedule).where(CallSchedule.user_id == user_id))).scalars().all()
        assert len(scheds_before) == 1
        rule_obj.next_run_at = inside_dt - timedelta(minutes=1)
        await db.commit()
        count2 = await process_due_automations(db, now_utc=inside_dt)
        assert count2 == 0
        scheds_after = (await db.execute(select(CallSchedule).where(CallSchedule.user_id == user_id))).scalars().all()
        assert len(scheds_after) == 1

        # Create stale INITIATING schedule and test job recovery
        stale_sched = CallSchedule(
            user_id=user_id,
            contact_id=contact_id,
            scheduled_time=inside_dt - timedelta(minutes=15),
            status=CallStatus.INITIATING,
            attempts_count=1,
            max_attempts=3,
            updated_at=inside_dt - timedelta(minutes=15),
        )
        db.add(stale_sched)
        await db.commit()
        recovered = await recover_stale_jobs(db, stale_minutes=5, now_utc=inside_dt)
        assert recovered == 1
        await db.refresh(stale_sched)
        assert stale_sched.status == CallStatus.SCHEDULED


def test_in_memory_rate_limiter_enforces_limit():
    from fastapi import HTTPException
    limiter = SlidingWindowRateLimiter()
    limiter.check("test:user1", max_requests=2, window_seconds=60)
    limiter.check("test:user1", max_requests=2, window_seconds=60)
    with pytest.raises(HTTPException) as exc_info:
        limiter.check("test:user1", max_requests=2, window_seconds=60)
    assert exc_info.value.status_code == 429
    assert int(exc_info.value.headers["Retry-After"]) >= 1


def test_arq_worker_settings_and_native_tzdata_dst():
    from zoneinfo import ZoneInfo
    from backend.app.worker.scheduler import WorkerSettings

    assert len(WorkerSettings.functions) == 1
    assert len(WorkerSettings.cron_jobs) == 1
    assert WorkerSettings.redis_settings.host == "localhost"

    # Verify native IANA tzdata works on Windows including US Eastern DST transition
    ny_tz = ZoneInfo("America/New_York")
    assert isinstance(ny_tz, ZoneInfo)
    winter_rule = AutomationRule(
        user_id=1,
        title="DST Winter",
        action_type="CALL",
        frequency="daily",
        run_time_local="09:00",
        timezone="America/New_York",
        calling_window_start="08:00",
        calling_window_end="20:00",
    )
    summer_rule = AutomationRule(
        user_id=1,
        title="DST Summer",
        action_type="CALL",
        frequency="daily",
        run_time_local="09:00",
        timezone="America/New_York",
        calling_window_start="08:00",
        calling_window_end="20:00",
    )
    winter_next = compute_next_run_at(winter_rule, after_utc=datetime(2026, 1, 15, 10, 0, tzinfo=timezone.utc))
    summer_next = compute_next_run_at(summer_rule, after_utc=datetime(2026, 7, 15, 10, 0, tzinfo=timezone.utc))
    # 09:00 EST is 14:00 UTC in winter; 09:00 EDT is 13:00 UTC in summer
    assert winter_next.hour == 14
    assert summer_next.hour == 13
