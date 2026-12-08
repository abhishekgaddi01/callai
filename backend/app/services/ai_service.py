from datetime import datetime, timezone
import json
import re
from typing import Any, Dict, List, Optional, Tuple
import httpx
from backend.app.core.config import settings


class AIService:
    """
    Core AI inference and provider diagnostics engine.
    Supports OpenAI (with org/project billing headers and quota error classification),
    optional Gemini fallback, and deterministic English/Hindi/Kannada linguistic generation.
    """

    _last_provider_diagnostic: Dict[str, Any] = {
        "provider": "uninitialized",
        "status": "unknown",
        "error_code": None,
        "detail": None,
        "checked_at": None,
    }

    @classmethod
    def _openai_base_url(cls) -> str:
        return (settings.OPENAI_BASE_URL or "https://api.openai.com/v1").rstrip("/")

    @classmethod
    def _openai_headers(cls) -> Dict[str, str]:
        headers = {"Authorization": f"Bearer {settings.OPENAI_API_KEY}"}
        if settings.OPENAI_ORG_ID:
            headers["OpenAI-Organization"] = settings.OPENAI_ORG_ID
        if settings.OPENAI_PROJECT_ID:
            headers["OpenAI-Project"] = settings.OPENAI_PROJECT_ID
        return headers

    @classmethod
    def _record_diagnostic(
        cls,
        provider: str,
        status_label: str,
        error_code: Optional[str] = None,
        detail: Optional[str] = None,
    ) -> Dict[str, Any]:
        diag = {
            "provider": provider,
            "status": status_label,
            "error_code": error_code,
            "detail": detail,
            "checked_at": datetime.now(timezone.utc).isoformat(),
        }
        cls._last_provider_diagnostic = diag
        return diag

    @staticmethod
    def _classify_openai_http_error(status_code: int, body_text: str) -> Tuple[str, str, str]:
        """Classify OpenAI HTTP errors without exposing secret credentials."""
        code = f"http_{status_code}"
        msg = f"OpenAI HTTP {status_code}"
        try:
            payload = json.loads(body_text)
            err = payload.get("error") or {}
            code = err.get("code") or err.get("type") or code
            if err.get("message"):
                # Strip anything resembling sk- keys just in case
                msg = re.sub(r"sk-[A-Za-z0-9\-_]{8,}", "sk-***", str(err["message"]))[:240]
        except Exception:
            pass

        if status_code == 429 and code == "insufficient_quota":
            return (
                "insufficient_quota",
                "insufficient_quota",
                f"{msg} — check billing credits, OPENAI_ORG_ID, or OPENAI_PROJECT_ID configuration.",
            )
        if status_code == 429:
            return ("rate_limited", code, msg)
        if status_code in (401, 403):
            return ("invalid_credentials", code, msg)
        return ("provider_error", code, msg)

    @classmethod
    async def call_chat_completion(
        cls,
        messages: List[Dict[str, str]],
        temperature: float = 0.5,
        json_mode: bool = False,
        timeout: float = 18.0,
    ) -> Tuple[Optional[str], str, Dict[str, Any]]:
        """
        Execute chat completion against OpenAI, falling back to Gemini if configured,
        or returning (None, 'deterministic_fallback', diagnostic).
        """
        if settings.OPENAI_API_KEY:
            payload: Dict[str, Any] = {
                "model": settings.OPENAI_MODEL,
                "messages": messages,
                "temperature": temperature,
            }
            if json_mode:
                payload["response_format"] = {"type": "json_object"}

            try:
                async with httpx.AsyncClient(timeout=timeout) as client:
                    response = await client.post(
                        f"{cls._openai_base_url()}/chat/completions",
                        headers=cls._openai_headers(),
                        json=payload,
                    )
                    if response.status_code == 200:
                        data = response.json()
                        text = data["choices"][0]["message"]["content"].strip()
                        diag = cls._record_diagnostic("openai", "healthy")
                        return text, "openai", diag

                    status_label, err_code, detail = cls._classify_openai_http_error(
                        response.status_code, response.text
                    )
                    cls._record_diagnostic("openai", status_label, err_code, detail)
            except Exception as exc:
                cls._record_diagnostic("openai", "network_error", type(exc).__name__, str(exc)[:200])
        else:
            cls._record_diagnostic("openai", "unconfigured", "missing_api_key", "OPENAI_API_KEY is not set.")

        # Secondary LLM fallback: Google Gemini if key is available
        if settings.GEMINI_API_KEY:
            try:
                joined_prompt = "\n".join(f"{m['role'].upper()}: {m['content']}" for m in messages)
                if json_mode:
                    joined_prompt += "\nReturn strictly valid JSON only."
                async with httpx.AsyncClient(timeout=timeout) as client:
                    g_res = await client.post(
                        "https://generativelanguage.googleapis.com/v1beta/models/gemini-2.0-flash:generateContent",
                        headers={"x-goog-api-key": settings.GEMINI_API_KEY},
                        json={
                            "contents": [{"parts": [{"text": joined_prompt}]}],
                            "generationConfig": {"temperature": temperature},
                        },
                    )
                    if g_res.status_code == 200:
                        g_data = g_res.json()
                        text = g_data["candidates"][0]["content"]["parts"][0]["text"].strip()
                        if json_mode and text.startswith("```"):
                            text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text, flags=re.IGNORECASE | re.DOTALL).strip()
                        diag = cls._record_diagnostic("gemini", "healthy")
                        return text, "gemini", diag
                    cls._record_diagnostic("gemini", "provider_error", f"http_{g_res.status_code}")
            except Exception as exc:
                cls._record_diagnostic("gemini", "network_error", type(exc).__name__, str(exc)[:200])

        return None, "deterministic_fallback", dict(cls._last_provider_diagnostic)

    @classmethod
    def get_provider_health(cls) -> Dict[str, Any]:
        """Return sanitized provider configuration and recent diagnostic status (never exposes keys)."""
        return {
            "openai_configured": bool(settings.OPENAI_API_KEY),
            "openai_model": settings.OPENAI_MODEL,
            "openai_base_url": cls._openai_base_url(),
            "openai_org_configured": bool(settings.OPENAI_ORG_ID),
            "openai_project_configured": bool(settings.OPENAI_PROJECT_ID),
            "gemini_configured": bool(settings.GEMINI_API_KEY),
            "deterministic_fallback_available": True,
            "last_diagnostic": dict(cls._last_provider_diagnostic),
        }

    @classmethod
    async def probe_openai_health(cls) -> Dict[str, Any]:
        """Actively verify OpenAI API key/org/quota connectivity via GET /models."""
        if not settings.OPENAI_API_KEY:
            diag = cls._record_diagnostic("openai", "unconfigured", "missing_api_key", "OPENAI_API_KEY is not set.")
            return {**cls.get_provider_health(), "live_probe": diag}

        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                res = await client.get(
                    f"{cls._openai_base_url()}/models",
                    headers=cls._openai_headers(),
                )
                if res.status_code == 200:
                    diag = cls._record_diagnostic("openai", "healthy")
                else:
                    status_label, err_code, detail = cls._classify_openai_http_error(res.status_code, res.text)
                    diag = cls._record_diagnostic("openai", status_label, err_code, detail)
        except Exception as exc:
            diag = cls._record_diagnostic("openai", "network_error", type(exc).__name__, str(exc)[:200])

        return {**cls.get_provider_health(), "live_probe": diag}

    @classmethod
    async def generate_message_suggestion(
        cls,
        intent: str,
        language: str = "en",
        tone: str = "polite",
        recipient_name: str = "",
    ) -> Dict[str, Any]:
        """
        Generates or refines an audio call message in English, Hindi, or Kannada.
        Uses OpenAI/Gemini when healthy, or the built-in deterministic localization engine.
        """
        prompt = (
            f"Act as CallMate AI, a personal call assistant in India. "
            f"Write a spoken phone message for recipient '{recipient_name or 'there'}' "
            f"with intent: '{intent}'. Tone: {tone}. Language: {language} (use English, Hindi, or Kannada script). "
            f"Provide a brief title and the exact spoken message. Return JSON with 'title' and 'content'."
        )
        raw_json, _provider, _diag = await cls.call_chat_completion(
            messages=[{"role": "user", "content": prompt}],
            temperature=0.7,
            json_mode=True,
            timeout=15.0,
        )
        if raw_json:
            try:
                result = json.loads(raw_json)
                content = result.get("content") or intent
                title = result.get("title") or f"Call regarding {intent[:30]}"
                return {
                    "suggested_title": title,
                    "suggested_content": content,
                    "language": language,
                    "tone": tone,
                    "character_count": len(content),
                    "estimated_audio_duration_seconds": round(len(content) / 14.0, 1),
                }
            except Exception:
                pass

        # Built-in multilingual linguistic generation
        name_part = f" {recipient_name}" if recipient_name else ""
        if language == "kn":  # Kannada
            if tone == "urgent":
                content = f"ನಮಸ್ಕಾರ{name_part}, ಇದು ತುರ್ತು ಸಂದೇಶ: {intent}. ದಯವಿಟ್ಟು ಆದಷ್ಟು ಬೇಗ ಸಂಪರ್ಕಿಸಿ."
            elif tone == "formal":
                content = f"ನಮಸ್ಕಾರ{name_part}. ನಾನು ಕಾಲ್‌ಮೇಟ್ ಎಐ ಮೂಲಕ ಕರೆ ಮಾಡುತ್ತಿದ್ದೇನೆ. ವಿಷಯ: {intent}. ನಿಮ್ಮ ಅನುಕೂಲಕ್ಕೆ ತಕ್ಕಂತೆ ತಿಳಿಸಿ."
            else:
                content = f"ಹಲೋ{name_part}, ನಮಸ್ಕಾರ! ಇದು ಕಾಲ್‌ಮೇಟ್ ಎಐ ಸಂದೇಶ: {intent}. ಸಮಯ ಸಿಕ್ಕಾಗ ತಿಳಿಸಿ."
            title = f"ಕರೆ ಸಂದೇಶ: {intent[:25]}..."
        elif language == "hi":  # Hindi
            if tone == "urgent":
                content = f"नमस्ते{name_part}, यह एक महत्वपूर्ण कॉल है: {intent}। कृपया जल्द से जल्द संपर्क करें।"
            elif tone == "formal":
                content = f"सादर प्रणाम{name_part}। यह कॉल कॉलमेट एआई के माध्यम से है। विषय: {intent}। कृपया अपनी सुविधानुसार सूचित करें।"
            else:
                content = f"नमस्ते{name_part}! यह कॉलमेट एआई का संदेश है: {intent}। समय मिलने पर जवाब दीजिएगा।"
            title = f"कॉल संदेश: {intent[:25]}..."
        else:  # English default
            if tone == "urgent":
                content = f"Hello{name_part}, this is an urgent notification regarding: {intent}. Please get back at your earliest convenience."
            elif tone == "formal":
                content = f"Good day{name_part}. This message is conveyed via CallMate AI regarding: {intent}. Kindly respond at your earliest convenience."
            elif tone == "friendly":
                content = f"Hi{name_part}! Just reaching out via CallMate AI regarding: {intent}. Looking forward to catching up soon."
            else:
                content = f"Hello{name_part}. This is a reminder from CallMate AI regarding: {intent}."
            title = f"Call regarding: {intent[:30]}"

        return {
            "suggested_title": title,
            "suggested_content": content,
            "language": language,
            "tone": tone,
            "character_count": len(content),
            "estimated_audio_duration_seconds": round(len(content) / 14.0, 1),
        }

    @staticmethod
    def extract_summary_and_action_items(transcript: str, language: str = "en") -> Dict[str, Any]:
        """Extracts concise summary and grounded action items from a call transcript."""
        cleaned = (transcript or "").strip()
        if not cleaned:
            return {
                "summary": "No transcript available for this call attempt.",
                "action_items": [],
            }

        sentences = [s.strip() for s in re.split(r"(?<=[.!?।])\s+", cleaned) if s.strip()]
        summary_body = " ".join(sentences[:2])
        if len(summary_body) > 220:
            summary_body = summary_body[:217].rstrip() + "..."
        summary = f"Summary ({language.upper()}): {summary_body}"

        action_items: List[str] = []
        action_keywords = (
            "call back",
            "callback",
            "follow up",
            "followup",
            "send",
            "confirm",
            "schedule",
            "tomorrow",
            "meeting",
            "pay",
            "remind",
            "please",
            "कॉल",
            "भेज",
            "ಕರೆ",
            "ಕಳುಹಿಸ",
        )
        for sent in sentences:
            low = sent.lower()
            if any(k in low for k in action_keywords):
                action_items.append(sent[:140])
            if len(action_items) >= 3:
                break

        if not action_items:
            action_items.append("Review call outcome and schedule follow-up if needed.")

        return {
            "summary": summary,
            "action_items": action_items,
        }
