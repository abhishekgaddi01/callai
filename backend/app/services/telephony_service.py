import logging
import uuid
from typing import Any, Dict, List
from urllib.parse import quote

import httpx

from backend.app.core.config import settings

logger = logging.getLogger(__name__)


class TelephonyService:
    @staticmethod
    def _twilio_credentials() -> tuple[str, str, str]:
        sid = (settings.TELEPHONY_ACCOUNT_SID or settings.TWILIO_ACCOUNT_SID or "").strip()
        token = (settings.TELEPHONY_AUTH_TOKEN or settings.TWILIO_AUTH_TOKEN or "").strip()
        from_num = (settings.TELEPHONY_FROM_NUMBER or "").strip()
        return sid, token, from_num

    @staticmethod
    def _public_base() -> str:
        return (settings.PUBLIC_BASE_URL or settings.FRONTEND_URL or "http://localhost:8000").rstrip("/")

    @classmethod
    async def initiate_call(
        cls,
        to_phone: str,
        message_text: str,
        voice_id: str = "alloy",
        callback_url: str = "",
        language: str = "en-IN",
    ) -> Dict[str, Any]:
        """
        Dispatches outbound telephony call using configured provider (Twilio or dev Mock).
        Never returns a fake Twilio success when TELEPHONY_PROVIDER=twilio fails or lacks credentials.
        """
        provider = (settings.TELEPHONY_PROVIDER or "mock").lower().strip()
        sid, token, from_num = cls._twilio_credentials()

        if provider == "twilio":
            if not (sid and token and from_num):
                logger.error("Twilio selected but TELEPHONY_ACCOUNT_SID / AUTH_TOKEN / FROM_NUMBER are incomplete.")
                return {
                    "success": False,
                    "call_sid": None,
                    "status": "FAILED",
                    "provider": "twilio",
                    "error": "Twilio credentials are not configured.",
                }

            base = cls._public_base()
            twiml_url = callback_url or (
                f"{base}/api/v1/webhooks/twilio/twiml"
                f"?msg={quote(message_text[:400])}&lang={quote(language)}&voice={quote(voice_id)}"
            )
            status_callback = f"{base}/api/v1/webhooks/telephony/callback"
            form_payload: List[tuple[str, str]] = [
                ("To", to_phone),
                ("From", from_num),
                ("Url", twiml_url),
                ("StatusCallback", status_callback),
                ("StatusCallbackMethod", "POST"),
                ("StatusCallbackEvent", "initiated"),
                ("StatusCallbackEvent", "ringing"),
                ("StatusCallbackEvent", "answered"),
                ("StatusCallbackEvent", "completed"),
            ]

            try:
                url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Calls.json"
                async with httpx.AsyncClient(timeout=15.0) as client:
                    resp = await client.post(url, data=form_payload, auth=(sid, token))
                if resp.status_code in (200, 201):
                    call_data = resp.json()
                    return {
                        "success": True,
                        "call_sid": call_data.get("sid"),
                        "status": "QUEUED",
                        "provider": "twilio",
                    }
                logger.error(f"Twilio outbound call rejected ({resp.status_code}): {resp.text[:300]}")
                return {
                    "success": False,
                    "call_sid": None,
                    "status": "FAILED",
                    "provider": "twilio",
                    "error": f"Twilio API error HTTP {resp.status_code}",
                }
            except Exception as exc:
                logger.error(f"Twilio outbound call failed: {exc}")
                return {
                    "success": False,
                    "call_sid": None,
                    "status": "FAILED",
                    "provider": "twilio",
                    "error": str(exc)[:240],
                }

        if settings.APP_ENV == "production":
            return {
                "success": False,
                "call_sid": None,
                "status": "FAILED",
                "provider": provider,
                "error": "No live telephony provider configured for production.",
            }

        # Explicit mock provider for development/test verification
        mock_sid = f"CA_{uuid.uuid4().hex[:24]}"
        return {
            "success": True,
            "call_sid": mock_sid,
            "status": "QUEUED",
            "provider": "mock",
        }
