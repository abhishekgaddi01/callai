import re
from dataclasses import dataclass, field
from typing import Any, Dict, Optional


@dataclass
class IntentResult:
    """Structured multilingual intent classification result."""

    intent: str  # GENERAL_QA | OUTBOUND_CALL | SCHEDULE_CALL | SEND_SMS | SEND_EMAIL | SAVE_MEMORY | CREATE_AUTOMATION | VIEW_STATUS
    language: str  # en | hi | kn
    confidence: float
    requires_confirmation: bool
    entities: Dict[str, Any] = field(default_factory=dict)


class IntentService:
    """
    Lightweight multilingual NLU classifier supporting English, Hindi, and Kannada.
    Detects intents and extracts entities (phone, email, contact name, time hint, message body)
    without executing any side-effect automatically.
    """

    SIDE_EFFECT_INTENTS = {
        "OUTBOUND_CALL",
        "SCHEDULE_CALL",
        "SEND_SMS",
        "SEND_EMAIL",
        "SAVE_MEMORY",
        "CREATE_AUTOMATION",
    }

    _PHONE_RE = re.compile(r"(\+?\d[\d\s\-]{7,15}\d)")
    _EMAIL_RE = re.compile(r"([a-zA-Z0-9._%+\-]+@[a-zA-Z0-9.\-]+\.[a-zA-Z]{2,})")

    @staticmethod
    def detect_language(text: str, preferred_language: Optional[str] = None) -> str:
        """Detect English ('en'), Hindi ('hi'), or Kannada ('kn') from Unicode script or keywords."""
        if any("\u0c80" <= ch <= "\u0cff" for ch in text):
            return "kn"
        if any("\u0900" <= ch <= "\u097f" for ch in text):
            return "hi"
        lower = text.lower()
        if any(tok in lower for tok in ("kannada", "ಕನ್ನಡ", "maadi", "kalsi", "nenapidu")):
            return "kn"
        if any(tok in lower for tok in ("hindi", "kijiye", "bhejo", "yaad rakhna", "karo")):
            return "hi"
        if preferred_language in ("en", "hi", "kn"):
            return preferred_language
        return "en"

    @classmethod
    def classify(cls, prompt: str, preferred_language: Optional[str] = None) -> IntentResult:
        """Classify user natural language prompt into a typed IntentResult."""
        text = (prompt or "").strip()
        lower = text.lower()
        lang = cls.detect_language(text, preferred_language)

        entities: Dict[str, Any] = {}
        phone_match = cls._PHONE_RE.search(text)
        if phone_match:
            entities["phone"] = re.sub(r"[\s\-]", "", phone_match.group(1))
        email_match = cls._EMAIL_RE.search(text)
        if email_match:
            entities["email"] = email_match.group(1)

        # Extract recipient name pattern e.g. "call Rahul", "message Anita", "email Dr. Rao"
        name_match = re.search(
            r"\b(?:call|dial|ring|sms|text|message|email|mail|remind|कॉल|मैसेज|ईमेल|ಕರೆ|ಸಂದೇಶ|ಇಮೇಲ್)\s+(?:to\s+)?([A-Za-z\u0900-\u097F\u0C80-\u0CFF][A-Za-z\u0900-\u097F\u0C80-\u0CFF\.\s]{1,30}?)(?=\s+(?:at|on|about|saying|that|with|tomorrow|today|every|daily|weekly|to|regarding)\b|[,.!?]|$)",
            text,
            flags=re.IGNORECASE,
        )
        if name_match:
            candidate = name_match.group(1).strip()
            if candidate.lower() not in {"me", "him", "her", "them", "someone", "user", "back"}:
                entities["recipient_name"] = candidate

        # 1. Automation / recurring rule
        if any(
            k in lower
            for k in (
                "every day",
                "everyday",
                "daily",
                "every week",
                "weekly",
                "every month",
                "monthly",
                "हर दिन",
                "रोज़",
                "रोज",
                "साप्ताहिक",
                "प्रತಿದಿನ",
                "ಪ್ರತಿದಿನ",
                "ಪ್ರತಿ ವಾರ",
                "ತಿಂಗಳಿಗೊಮ್ಮೆ",
            )
        ):
            action_type = "CALL"
            if any(k in lower for k in ("email", "ईमेल", "ಇಮೇಲ್")):
                action_type = "EMAIL"
            elif any(k in lower for k in ("sms", "text", "message", "मैसेज", "ಸಂದೇಶ")):
                action_type = "SMS"
            freq = "daily"
            if any(k in lower for k in ("week", "weekly", "सप्ताह", "ವಾರ")):
                freq = "weekly"
            elif any(k in lower for k in ("month", "monthly", "महीन", "ತಿಂಗಳು")):
                freq = "monthly"
            entities["frequency"] = freq
            entities["action_type"] = action_type
            return IntentResult(
                intent="CREATE_AUTOMATION",
                language=lang,
                confidence=0.88,
                requires_confirmation=True,
                entities=entities,
            )

        # 2. Memory save intent
        if any(
            k in lower
            for k in (
                "remember that",
                "remember my",
                "save memory",
                "keep in mind",
                "याद रख",
                "मेमोरी",
                "ನೆನಪಿಡಿ",
                "ನೆನಪಿಟ್ಟುಕೊಳ್ಳಿ",
            )
        ):
            return IntentResult(
                intent="SAVE_MEMORY",
                language=lang,
                confidence=0.90,
                requires_confirmation=True,
                entities=entities,
            )

        # 3. Email dispatch intent
        if any(
            k in lower
            for k in ("send email", "email ", "mail ", "send an email", "ईमेल भेज", "मेल भेज", "ಇಮೇಲ್ ಕಳುಹಿಸ")
        ) or ("email" in entities and any(k in lower for k in ("send", "write", "compose", "भेज", "ಕಳುಹಿಸ"))):
            return IntentResult(
                intent="SEND_EMAIL",
                language=lang,
                confidence=0.89,
                requires_confirmation=True,
                entities=entities,
            )

        # 4. SMS dispatch intent
        if any(
            k in lower
            for k in ("send sms", "send a text", "text message", "send message", "sms ", "मैसेज भेज", "एसएमएस", "ಸಂದೇಶ ಕಳುಹಿಸ")
        ):
            return IntentResult(
                intent="SEND_SMS",
                language=lang,
                confidence=0.88,
                requires_confirmation=True,
                entities=entities,
            )

        # 5. Scheduled call vs immediate outbound call
        if any(
            k in lower
            for k in (
                "schedule a call",
                "schedule call",
                "call tomorrow",
                "call at ",
                "remind me to call",
                "कॉल शेड्यूल",
                "कल कॉल",
                "ಕರೆ ನಿಗದಿ",
                "ನಾಳೆ ಕರೆ",
            )
        ):
            return IntentResult(
                intent="SCHEDULE_CALL",
                language=lang,
                confidence=0.89,
                requires_confirmation=True,
                entities=entities,
            )

        if any(
            k in lower
            for k in (
                "call ",
                "place a call",
                "make a call",
                "dial ",
                "ring ",
                "कॉल कर",
                "फ़ोन कर",
                "फोन कर",
                "ಕರೆ ಮಾಡ",
                "ಫೋನ್ ಮಾಡ",
            )
        ):
            return IntentResult(
                intent="OUTBOUND_CALL",
                language=lang,
                confidence=0.85,
                requires_confirmation=True,
                entities=entities,
            )

        # 6. Read-only status / overview query
        if any(
            k in lower
            for k in (
                "upcoming call",
                "scheduled call",
                "call history",
                "summary",
                "status",
                "how many",
                "list ",
                "आगामी कॉल",
                "स्थिति",
                "ಮುಂಬರುವ ಕರೆ",
                "ಸ್ಥಿತಿ",
            )
        ):
            return IntentResult(
                intent="VIEW_STATUS",
                language=lang,
                confidence=0.84,
                requires_confirmation=False,
                entities=entities,
            )

        return IntentResult(
            intent="GENERAL_QA",
            language=lang,
            confidence=0.75,
            requires_confirmation=False,
            entities=entities,
        )
