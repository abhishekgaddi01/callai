import html
import json
import logging
from datetime import datetime, timezone
from typing import Dict
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.config import settings
from backend.app.core.database import get_db
from backend.app.core.security import verify_twilio_signature, verify_webhook_signature
from backend.app.models.call import CallLog, CallSchedule, CallStatus
from backend.app.models.contact import Contact
from backend.app.models.telephony import CallAttempt, ProviderWebhookEvent
from backend.app.services.ai_service import AIService

logger = logging.getLogger(__name__)

router = APIRouter()


def _map_twilio_language(lang: str) -> str:
    lowered = (lang or "en").lower()
    if lowered.startswith("hi"):
        return "hi-IN"
    if lowered.startswith("kn"):
        return "kn-IN"
    if lowered.startswith("en-in"):
        return "en-IN"
    return "en-IN"


def _build_twiml_response(message_text: str, language: str = "en-IN", gather_action: str = "") -> str:
    safe_msg = html.escape(message_text or "Hello from CallMate AI.")
    twiml_lang = html.escape(_map_twilio_language(language))
    if gather_action:
        safe_action = html.escape(gather_action)
        return (
            '<?xml version="1.0" encoding="UTF-8"?>'
            "<Response>"
            f'<Gather input="speech" language="{twiml_lang}" action="{safe_action}" method="POST" timeout="4">'
            f'<Say language="{twiml_lang}">{safe_msg}</Say>'
            "</Gather>"
            "</Response>"
        )
    return (
        '<?xml version="1.0" encoding="UTF-8"?>'
        "<Response>"
        f'<Say language="{twiml_lang}">{safe_msg}</Say>'
        "</Response>"
    )


async def _parse_webhook_payload(request: Request) -> tuple[bytes, Dict[str, str]]:
    body_bytes = await request.body()
    content_type = (request.headers.get("content-type") or "").lower()
    if "application/json" in content_type:
        try:
            raw_json = json.loads(body_bytes.decode("utf-8") or "{}")
            return body_bytes, {str(k): str(v) for k, v in raw_json.items()}
        except Exception:
            pass
    try:
        form_data = await request.form()
        return body_bytes, {str(k): str(v) for k, v in form_data.items()}
    except Exception:
        try:
            raw_json = json.loads(body_bytes.decode("utf-8") or "{}")
            return body_bytes, {str(k): str(v) for k, v in raw_json.items()}
        except Exception:
            return body_bytes, {}


def _enforce_webhook_security(request: Request, body_bytes: bytes, params: Dict[str, str]) -> None:
    """
    Verify webhook HMAC/Twilio signatures whenever configured or supplied in headers.
    In production, missing signatures are also rejected when verification is enabled.
    """
    cm_sig = request.headers.get("X-CallMate-Signature")
    tw_sig = request.headers.get("X-Twilio-Signature")
    twilio_token = (settings.TELEPHONY_AUTH_TOKEN or settings.TWILIO_AUTH_TOKEN or "").strip()

    if tw_sig:
        if not verify_twilio_signature(str(request.url), params, tw_sig, twilio_token):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid Twilio webhook signature")
        return

    if cm_sig:
        if not verify_webhook_signature(body_bytes, cm_sig):
            raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook HMAC signature")
        return

    if settings.APP_ENV == "production":
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Webhook signature header required")


@router.api_route("/twilio/twiml", methods=["GET", "POST"], operation_id="twilio_twiml_prompt")
async def serve_twilio_twiml(
    msg: str = Query("Hello, this is CallMate AI calling with an update."),
    lang: str = Query("en-IN"),
):
    """Serve valid XML TwiML instructions for Twilio outbound and inbound calls."""
    xml = _build_twiml_response(msg, lang)
    return Response(content=xml, media_type="application/xml")


@router.post("/twilio/inbound", operation_id="twilio_inbound_call_webhook")
async def twilio_inbound_call(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Handle inbound Twilio calls securely:
    - Verifies Twilio signature when provided/in production
    - Resolves caller contact & owning user for inbound routing
    - Persists inbound ProviderWebhookEvent & CallLog
    - Returns multilingual TwiML prompt with speech gathering
    """
    body_bytes, data = await _parse_webhook_payload(request)
    _enforce_webhook_security(request, body_bytes, data)

    call_sid = data.get("CallSid") or f"IN_{int(datetime.now(timezone.utc).timestamp())}"
    from_phone = (data.get("From") or "Unknown").strip()
    speech_result = (data.get("SpeechResult") or "").strip()

    # Lookup matching contact by exact phone or trailing 10 digits
    digits = "".join(ch for ch in from_phone if ch.isdigit())[-10:]
    matched_contact = None
    if digits:
        c_res = await db.execute(select(Contact).where(Contact.phone.contains(digits)).limit(1))
        matched_contact = c_res.scalars().first()

    webhook_event = ProviderWebhookEvent(
        provider_name="twilio_inbound",
        event_type="call.inbound_speech" if speech_result else "call.inbound",
        call_sid=call_sid,
        payload_json=json.dumps(data),
        signature=request.headers.get("X-Twilio-Signature") or request.headers.get("X-CallMate-Signature"),
        processed=bool(matched_contact),
        processing_notes=(
            f"Routed to user #{matched_contact.user_id} contact #{matched_contact.id}"
            if matched_contact
            else "Unmatched caller number"
        ),
    )
    db.add(webhook_event)

    lang = matched_contact.preferred_language if matched_contact and matched_contact.preferred_language else "en"
    if matched_contact:
        existing_res = await db.execute(
            select(CallLog).where(CallLog.telephony_call_sid == call_sid)
        )
        call_log = existing_res.scalars().first()
        summary_info = AIService.extract_summary_and_action_items(speech_result, language=lang) if speech_result else None
        now = datetime.now(timezone.utc)

        if not call_log:
            call_log = CallLog(
                user_id=matched_contact.user_id,
                contact_id=matched_contact.id,
                recipient_phone=from_phone,
                telephony_provider="twilio_inbound",
                telephony_call_sid=call_sid,
                status=CallStatus.IN_PROGRESS if not speech_result else CallStatus.COMPLETED,
                transcript=speech_result or None,
                summary=summary_info["summary"] if summary_info else None,
                action_items=json.dumps(summary_info["action_items"]) if summary_info else None,
                started_at=now,
                ended_at=now if speech_result else None,
            )
            db.add(call_log)
        else:
            if speech_result:
                call_log.transcript = f"{call_log.transcript or ''} {speech_result}".strip()
                extracted = AIService.extract_summary_and_action_items(call_log.transcript, language=lang)
                call_log.summary = extracted["summary"]
                call_log.action_items = json.dumps(extracted["action_items"])
                call_log.status = CallStatus.COMPLETED
                call_log.ended_at = now

    await db.commit()

    if speech_result:
        if lang == "hi":
            reply_prompt = "धन्यवाद। आपका संदेश दर्ज कर लिया गया है और जल्द ही जवाब दिया जाएगा।"
        elif lang == "kn":
            reply_prompt = "ಧನ್ಯವಾದಗಳು. ನಿಮ್ಮ ಸಂದೇಶವನ್ನು ದಾಖಲಿಸಲಾಗಿದೆ, ಶೀಘ್ರದಲ್ಲೇ ಸಂಪರ್ಕಿಸಲಾಗುವುದು."
        else:
            reply_prompt = "Thank you. Your message has been recorded for follow-up. Goodbye."
        return Response(content=_build_twiml_response(reply_prompt, lang), media_type="application/xml")

    caller_name = matched_contact.name if matched_contact else ""
    if lang == "hi":
        greet = f"नमस्ते {caller_name}, कॉलमेट एआई में आपका स्वागत है। कृपया अपना संदेश बोलें।"
    elif lang == "kn":
        greet = f"ನಮಸ್ಕಾರ {caller_name}, ಕಾಲ್‌ಮೇಟ್ ಎಐಗೆ ಸ್ವಾಗತ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಸಂದೇಶವನ್ನು ತಿಳಿಸಿ."
    else:
        greet = f"Hello {caller_name}, you have reached CallMate AI assistant. How can we help you today?"

    xml = _build_twiml_response(greet, lang, gather_action="/api/v1/webhooks/twilio/inbound")
    return Response(content=xml, media_type="application/xml")


@router.post("/telephony-callback", operation_id="telephony_provider_callback_legacy")
@router.post("/telephony/callback", operation_id="telephony_provider_callback_v1")
async def telephony_provider_callback(
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """
    Receives carrier/telephony callback events (Twilio or test harness).
    Verifies Twilio/HMAC signatures, persists ProviderWebhookEvent,
    updates CallSchedule, CallAttempt, CallLog, and auto-generates CallSummary on completion.
    """
    body_bytes, data = await _parse_webhook_payload(request)
    _enforce_webhook_security(request, body_bytes, data)

    call_sid = data.get("CallSid") or data.get("sid") or data.get("call_sid")
    raw_status = (data.get("CallStatus") or data.get("status") or "completed").upper()
    duration = float(data.get("CallDuration") or data.get("duration") or 0.0)
    error_message = data.get("ErrorMessage") or data.get("error_message") or data.get("error")
    transcript = (data.get("Transcript") or data.get("SpeechResult") or data.get("transcript") or "").strip()

    signature = request.headers.get("X-Twilio-Signature") or request.headers.get("X-CallMate-Signature")

    webhook_event = ProviderWebhookEvent(
        provider_name=settings.TELEPHONY_PROVIDER,
        event_type=f"call.{raw_status.lower()}",
        call_sid=call_sid,
        payload_json=json.dumps(data),
        signature=signature,
        processed=False,
    )
    db.add(webhook_event)
    await db.commit()

    if call_sid:
        res = await db.execute(
            select(CallSchedule)
            .options(selectinload(CallSchedule.contact), selectinload(CallSchedule.message))
            .where(CallSchedule.telephony_session_id == call_sid)
        )
        schedule = res.scalars().first()
        if schedule:
            now = datetime.now(timezone.utc)
            if raw_status in ("COMPLETED", "ANSWERED"):
                schedule.status = CallStatus.COMPLETED
            elif raw_status in ("BUSY", "NO-ANSWER", "FAILED", "REJECTED"):
                schedule.status = CallStatus.FAILED
            elif raw_status in ("CANCELED", "CANCELLED"):
                schedule.status = CallStatus.CANCELLED
            elif raw_status in ("IN-PROGRESS", "RINGING", "INITIATED", "QUEUED"):
                schedule.status = CallStatus.IN_PROGRESS

            # Update CallAttempt if recorded
            att_res = await db.execute(
                select(CallAttempt).where(CallAttempt.provider_call_sid == call_sid).order_by(CallAttempt.id.desc())
            )
            attempt = att_res.scalars().first()
            if attempt:
                attempt.status = raw_status
                if error_message:
                    attempt.error_message = error_message

            log_res = await db.execute(select(CallLog).where(CallLog.schedule_id == schedule.id))
            call_log = log_res.scalars().first()
            effective_transcript = transcript or (call_log.transcript if call_log else None) or (
                schedule.message.content if schedule.message and schedule.status == CallStatus.COMPLETED else ""
            )
            extracted = (
                AIService.extract_summary_and_action_items(effective_transcript, language=schedule.language or "en")
                if schedule.status == CallStatus.COMPLETED and effective_transcript
                else None
            )

            if not call_log:
                call_log = CallLog(
                    user_id=schedule.user_id,
                    schedule_id=schedule.id,
                    contact_id=schedule.contact_id,
                    message_id=schedule.message_id,
                    recipient_phone=schedule.contact.phone if schedule.contact else "Unknown",
                    telephony_provider=settings.TELEPHONY_PROVIDER,
                    telephony_call_sid=call_sid,
                    status=schedule.status,
                    duration_seconds=duration,
                    failure_reason=error_message if schedule.status == CallStatus.FAILED else None,
                    transcript=transcript or None,
                    summary=extracted["summary"] if extracted else None,
                    action_items=json.dumps(extracted["action_items"]) if extracted else None,
                    started_at=datetime.fromtimestamp(now.timestamp() - max(duration, 1.0), tz=timezone.utc),
                    ended_at=now,
                )
                db.add(call_log)
            else:
                call_log.status = schedule.status
                call_log.duration_seconds = duration
                if transcript:
                    call_log.transcript = transcript
                if extracted and not call_log.summary:
                    call_log.summary = extracted["summary"]
                    call_log.action_items = json.dumps(extracted["action_items"])
                if schedule.status == CallStatus.FAILED and error_message:
                    call_log.failure_reason = error_message
                call_log.ended_at = now

            webhook_event.processed = True
            webhook_event.processing_notes = f"Updated schedule #{schedule.id} to {schedule.status.value}"
            await db.commit()
            logger.info(f"Processed carrier callback for SID {call_sid}: schedule #{schedule.id} -> {schedule.status.value}")

    return {"status": "processed", "call_sid": call_sid, "raw_status": raw_status}
