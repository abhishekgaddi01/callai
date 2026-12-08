from typing import Any, Dict, Optional, Tuple
import httpx

from backend.app.core.config import settings
from backend.app.services.ai_service import AIService
from backend.app.services.storage_service import StorageService


class VoiceProviderError(Exception):
    """Structured error raised when STT/TTS provider cannot fulfill a request."""

    def __init__(self, status_code: int, code: str, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.code = code
        self.detail = detail


class VoiceService:
    """
    Multilingual Speech-to-Text (Whisper) and Text-to-Speech service.
    Handles English, Hindi, and Kannada reliably and reports genuine provider errors
    without generating fake transcripts or fake audio bytes.
    """

    ALLOWED_EXTENSIONS = {"mp3", "mp4", "mpeg", "mpga", "m4a", "wav", "webm", "ogg"}
    OPENAI_VOICES = {"alloy", "echo", "fable", "onyx", "nova", "shimmer"}
    LANGUAGE_HINTS = {"en": "en", "hi": "hi", "kn": "kn", "en-in": "en", "hi-in": "hi", "kn-in": "kn"}

    @classmethod
    def map_voice(cls, voice: Optional[str]) -> str:
        """Map CallMate regional/profile voice aliases onto OpenAI TTS voices."""
        if not voice:
            return "alloy"
        lowered = voice.lower().strip()
        if lowered in cls.OPENAI_VOICES:
            return lowered
        if lowered.startswith("hi") or "hindi" in lowered:
            return "nova"
        if lowered.startswith("kn") or "kannada" in lowered:
            return "shimmer"
        if lowered.startswith("en") or "english" in lowered:
            return "alloy"
        return "alloy"

    @classmethod
    async def transcribe_audio(
        cls,
        file_bytes: bytes,
        filename: str,
        content_type: Optional[str] = None,
        language: Optional[str] = None,
    ) -> Dict[str, Any]:
        """Transcribe uploaded audio via OpenAI Whisper without fabricated responses."""
        if not file_bytes:
            raise VoiceProviderError(400, "empty_audio", "Uploaded audio file is empty.")

        ext = (filename.rsplit(".", 1)[-1].lower() if "." in (filename or "") else "webm")
        if ext not in cls.ALLOWED_EXTENSIONS:
            raise VoiceProviderError(
                400,
                "unsupported_audio_format",
                f"Unsupported audio format '.{ext}'. Allowed: {sorted(cls.ALLOWED_EXTENSIONS)}",
            )

        if not settings.OPENAI_API_KEY:
            AIService._record_diagnostic("openai_stt", "unconfigured", "missing_api_key", "OPENAI_API_KEY is not set.")
            raise VoiceProviderError(
                503,
                "stt_unconfigured",
                "Speech-to-text requires an active OPENAI_API_KEY; no mock transcript was fabricated.",
            )

        lang_hint = cls.LANGUAGE_HINTS.get((language or "").lower().strip())
        data: Dict[str, str] = {"model": "whisper-1", "response_format": "verbose_json"}
        if lang_hint:
            data["language"] = lang_hint

        files = {
            "file": (
                filename or f"recording.{ext}",
                file_bytes,
                content_type or f"audio/{ext}",
            )
        }

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                res = await client.post(
                    f"{AIService._openai_base_url()}/audio/transcriptions",
                    headers=AIService._openai_headers(),
                    data=data,
                    files=files,
                )
        except Exception as exc:
            AIService._record_diagnostic("openai_stt", "network_error", type(exc).__name__, str(exc)[:200])
            raise VoiceProviderError(502, "stt_network_error", f"STT provider connection failed: {exc}")

        if res.status_code != 200:
            status_label, err_code, detail = AIService._classify_openai_http_error(res.status_code, res.text)
            AIService._record_diagnostic("openai_stt", status_label, err_code, detail)
            http_status = 429 if res.status_code == 429 else 502
            raise VoiceProviderError(http_status, err_code, detail)

        payload = res.json()
        AIService._record_diagnostic("openai_stt", "healthy")
        return {
            "text": (payload.get("text") or "").strip(),
            "language": payload.get("language") or lang_hint or "en",
            "duration_seconds": payload.get("duration"),
            "provider": "openai_whisper",
        }

    @classmethod
    async def synthesize_speech(
        cls,
        text: str,
        language: str = "en",
        voice: Optional[str] = None,
        speed: float = 1.0,
    ) -> Tuple[bytes, Dict[str, Any]]:
        """Synthesize spoken MP3 audio via OpenAI TTS without fabricated audio."""
        cleaned = (text or "").strip()
        if not cleaned:
            raise VoiceProviderError(400, "empty_text", "Text to synthesize cannot be empty.")
        if len(cleaned) > 4096:
            raise VoiceProviderError(400, "text_too_long", "Text exceeds 4096-character TTS limit.")

        if not settings.OPENAI_API_KEY:
            AIService._record_diagnostic("openai_tts", "unconfigured", "missing_api_key", "OPENAI_API_KEY is not set.")
            raise VoiceProviderError(
                503,
                "tts_unconfigured",
                "Text-to-speech requires an active OPENAI_API_KEY; no mock audio was fabricated.",
            )

        selected_voice = cls.map_voice(voice or language)
        clamped_speed = max(0.25, min(4.0, float(speed)))

        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                res = await client.post(
                    f"{AIService._openai_base_url()}/audio/speech",
                    headers={
                        **AIService._openai_headers(),
                        "Content-Type": "application/json",
                    },
                    json={
                        "model": "tts-1",
                        "input": cleaned,
                        "voice": selected_voice,
                        "speed": clamped_speed,
                        "response_format": "mp3",
                    },
                )
        except Exception as exc:
            AIService._record_diagnostic("openai_tts", "network_error", type(exc).__name__, str(exc)[:200])
            raise VoiceProviderError(502, "tts_network_error", f"TTS provider connection failed: {exc}")

        if res.status_code != 200:
            status_label, err_code, detail = AIService._classify_openai_http_error(res.status_code, res.text)
            AIService._record_diagnostic("openai_tts", status_label, err_code, detail)
            http_status = 429 if res.status_code == 429 else 502
            raise VoiceProviderError(http_status, err_code, detail)

        AIService._record_diagnostic("openai_tts", "healthy")
        audio_bytes = res.content
        file_path = await StorageService.save_audio_file(audio_bytes, "tts_output.mp3")
        return audio_bytes, {
            "voice_used": selected_voice,
            "language": language,
            "provider": "openai_tts",
            "file_path": file_path,
            "file_size_bytes": len(audio_bytes),
            "mime_type": "audio/mpeg",
        }
