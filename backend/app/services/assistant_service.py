import json
import re
from typing import Any, Dict, List, Optional
import httpx
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from backend.app.core.config import settings
from backend.app.models.assistant import AssistantMessage
from backend.app.models.call import CallSchedule, CallStatus
from backend.app.models.contact import Contact
from backend.app.models.memory import UserMemory
from backend.app.models.user import User


class AssistantService:
    """Natural-language AI assistant service for English, Hindi, and Kannada."""

    @staticmethod
    def detect_memory_candidate(message: str, language: str) -> Optional[Dict[str, str]]:
        """Detect explicit user requests to remember a personal preference (requires confirmation)."""
        lowered = message.strip().lower()
        triggers = (
            "remember that",
            "remember my",
            "save this preference",
            "always use",
            "prefer ",
            "याद रखें",
            "याद रखो",
            "ನೆನಪಿಡಿ",
            "ನೆನಪಿಟ್ಟುಕೊಳ್ಳಿ",
        )
        if not any(t in lowered for t in triggers):
            return None

        cleaned = re.sub(
            r"^(please\s+)?(remember that|remember my|save this preference[:\s]*)\s*",
            "",
            message.strip(),
            flags=re.IGNORECASE,
        ).strip()
        if len(cleaned) < 4:
            return None

        title = cleaned[:60] + ("..." if len(cleaned) > 60 else "")
        return {
            "category": "preference",
            "title": title,
            "content": cleaned,
            "language": language,
        }

    @staticmethod
    def build_suggested_actions(message: str, language: str) -> List[Dict[str, str]]:
        lowered = message.lower()
        actions: List[Dict[str, str]] = []
        if any(k in lowered for k in ("schedule", "call", "remind", "कॉल", "ಕರೆ")):
            actions.append({"label": "Schedule a Call", "href": "/schedules"})
        if any(k in lowered for k in ("message", "script", "draft", "sms", "email", "संदेश", "ಸಂದೇಶ")):
            actions.append({"label": "Open AI Composer", "href": "/composer"})
        if any(k in lowered for k in ("contact", "number", "phone", "संपर्क", "ಸಂಪರ್ಕ")):
            actions.append({"label": "Manage Contacts", "href": "/contacts"})
        if any(k in lowered for k in ("voice", "record", "speak", "आवाज़", "ಧ್ವನಿ")):
            actions.append({"label": "Voice Studio", "href": "/voices"})
        if any(k in lowered for k in ("memory", "remember", "preference", "याद", "ನೆನಪು")):
            actions.append({"label": "Personal AI Memory", "href": "/memory"})
        return actions[:3]

    @classmethod
    async def _fetch_user_context(cls, db: AsyncSession, current_user: User) -> Dict[str, Any]:
        """Load non-sensitive user context (never reads private call transcripts automatically)."""
        contacts_cnt = await db.execute(
            select(func.count(Contact.id)).where(Contact.user_id == current_user.id)
        )
        total_contacts = contacts_cnt.scalar() or 0

        sched_res = await db.execute(
            select(CallSchedule)
            .options(selectinload(CallSchedule.contact))
            .where(
                CallSchedule.user_id == current_user.id,
                CallSchedule.status.in_([CallStatus.SCHEDULED, CallStatus.QUEUED, CallStatus.INITIATING]),
            )
            .order_by(CallSchedule.scheduled_time.asc())
            .limit(3)
        )
        upcoming = sched_res.scalars().all()

        mem_res = await db.execute(
            select(UserMemory)
            .where(UserMemory.user_id == current_user.id, UserMemory.is_approved.is_(True))
            .order_by(UserMemory.updated_at.desc())
            .limit(5)
        )
        memories = mem_res.scalars().all()

        return {
            "total_contacts": total_contacts,
            "upcoming_calls": [
                {
                    "contact": s.contact.name if s.contact else "Contact",
                    "scheduled_time": s.scheduled_time.isoformat(),
                    "language": s.language,
                }
                for s in upcoming
            ],
            "approved_memories": [f"{m.title}: {m.content}" for m in memories],
        }

    @classmethod
    async def generate_reply(
        cls,
        db: AsyncSession,
        current_user: User,
        history: List[AssistantMessage],
        user_message: str,
        language: str = "en",
    ) -> Dict[str, Any]:
        """Generate a multilingual assistant reply grounded in live DB state."""
        ctx = await cls._fetch_user_context(db, current_user)
        memory_candidate = cls.detect_memory_candidate(user_message, language)
        actions = cls.build_suggested_actions(user_message, language)

        if settings.OPENAI_API_KEY:
            try:
                system_prompt = (
                    f"You are CallMate AI 2.0, a helpful personal call assistant for {current_user.full_name} in India. "
                    f"Respond clearly and concisely in language='{language}' ('en' English, 'hi' Hindi Devanagari, 'kn' Kannada script). "
                    f"Real workspace context (never invent extra calls/contacts): "
                    f"Contacts={ctx['total_contacts']}, "
                    f"Upcoming calls={json.dumps(ctx['upcoming_calls'])}, "
                    f"User approved memories={json.dumps(ctx['approved_memories'])}. "
                    f"Never fabricate call records or bypass explicit confirmation before sending or scheduling calls."
                )
                messages_payload = [{"role": "system", "content": system_prompt}]
                for h in history[-8:]:
                    messages_payload.append({"role": h.role, "content": h.content})
                messages_payload.append({"role": "user", "content": user_message})

                async with httpx.AsyncClient(timeout=18.0) as client:
                    res = await client.post(
                        "https://api.openai.com/v1/chat/completions",
                        headers={"Authorization": f"Bearer {settings.OPENAI_API_KEY}"},
                        json={
                            "model": settings.OPENAI_MODEL,
                            "messages": messages_payload,
                            "temperature": 0.5,
                        },
                    )
                    if res.status_code == 200:
                        reply_text = res.json()["choices"][0]["message"]["content"].strip()
                        return {
                            "reply": reply_text,
                            "suggested_memory": memory_candidate,
                            "suggested_actions": actions,
                        }
            except Exception:
                pass

        # Deterministic multilingual fallback grounded strictly in real DB data
        lowered = user_message.lower()
        first_name = (current_user.full_name or "there").split(" ")[0]
        upcoming_count = len(ctx["upcoming_calls"])
        contacts_count = ctx["total_contacts"]
        next_call = ctx["upcoming_calls"][0] if ctx["upcoming_calls"] else None

        if language == "kn":
            if memory_candidate:
                reply = (
                    f"ಸರಿ {first_name}, ನೀವು ಈ ಆದ್ಯತೆಯನ್ನು ಉಳಿಸಲು ಬಯಸುತ್ತೀರಿ: \"{memory_candidate['content']}\". "
                    f"ದಯವಿಟ್ಟು ಕೆಳಗಿನ ದೃಢೀಕರಣ ಬಟನ್ ಒತ್ತಿ ವೈಯಕ್ತಿಕ ಮೆಮೊರಿಗೆ ಸೇರಿಸಿ."
                )
            elif any(k in lowered for k in ("upcoming", "schedule", "call", "ಮುಂದಿನ", "ಕರೆ")):
                if next_call:
                    reply = (
                        f"ನಮಸ್ಕಾರ {first_name}! ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ {upcoming_count} ನಿಗದಿತ ಕರೆಗಳಿವೆ. "
                        f"ಮುಂದಿನ ಕರೆ: {next_call['contact']} ({next_call['scheduled_time']}). "
                        f"ಹೊಸ ಕರೆ ನಿಗದಿಪಡಿಸಲು Schedules ಪುಟವನ್ನು ಬಳಸಿ."
                    )
                else:
                    reply = (
                        f"ನಮಸ್ಕಾರ {first_name}! ಸದ್ಯಕ್ಕೆ ಯಾವುದೇ ನಿಗದಿತ ಕರೆಗಳಿಲ್ಲ. "
                        f"ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ {contacts_count} ಸಂಪರ್ಕಗಳಿವೆ. ಹೊಸ ಕರೆ ನಿಗದಿಪಡಿಸಲು Schedules ಪುಟಕ್ಕೆ ಹೋಗಿ."
                    )
            elif any(k in lowered for k in ("draft", "message", "script", "ಸಂದೇಶ")):
                reply = (
                    f"ಖಂಡಿತ {first_name}! ಕನ್ನಡದಲ್ಲಿ ಸ್ಪಷ್ಟ ಕರೆ ಸಂದೇಶವನ್ನು ತಯಾರಿಸಲು: "
                    f"\"ನಮಸ್ಕಾರ, ಇದು {first_name} ಅವರ ಕಡೆಯಿಂದ ಕಾಲ್‌ಮೇಟ್ ಎಐ ಸಂದೇಶ. ದಯವಿಟ್ಟು ನಿಮ್ಮ ಅನುಕೂಲಕ್ಕೆ ತಕ್ಕಂತೆ ಸಂಪರ್ಕಿಸಿ.\" "
                    f"ನೀವು ಇದನ್ನು AI Composer ನಲ್ಲಿ ಸಂಪಾದಿಸಿ ದೃಢೀಕರಿಸಬಹುದು."
                )
            else:
                reply = (
                    f"ನಮಸ್ಕಾರ {first_name}! ನಾನು ಕಾಲ್‌ಮೇಟ್ ಎಐ 2.0 ಸಹಾಯಕ. "
                    f"ನಿಮ್ಮ ಖಾತೆಯಲ್ಲಿ {contacts_count} ಸಂಪರ್ಕಗಳು ಮತ್ತು {upcoming_count} ಮುಂಬರುವ ಕರೆಗಳಿವೆ. "
                    f"ಕರೆ ಸಂದೇಶ ತಯಾರಿಸಲು, ಕರೆ ನಿಗದಿಪಡಿಸಲು, ಅಥವಾ ಆದ್ಯತೆಗಳನ್ನು ನಿರ್ವಹಿಸಲು ನನಗೆ ತಿಳಿಸಿ."
                )
        elif language == "hi":
            if memory_candidate:
                reply = (
                    f"जी {first_name}, आपने यह प्राथमिकता सहेजने के लिए कहा है: \"{memory_candidate['content']}\". "
                    f"कृपया नीचे दिए गए 'Save to Memory' बटन से इसकी पुष्टि करें।"
                )
            elif any(k in lowered for k in ("upcoming", "schedule", "call", "आगामी", "कॉल")):
                if next_call:
                    reply = (
                        f"नमस्ते {first_name}! आपके पास {upcoming_count} आगामी शेड्यूल की गई कॉल हैं। "
                        f"अगली कॉल: {next_call['contact']} ({next_call['scheduled_time']})। "
                        f"नई कॉल शेड्यूल करने के लिए Schedules पेज खोलें।"
                    )
                else:
                    reply = (
                        f"नमस्ते {first_name}! अभी कोई आगामी कॉल शेड्यूल नहीं है। "
                        f"आपके खाते में {contacts_count} संपर्क सहेजे गए हैं।"
                    )
            elif any(k in lowered for k in ("draft", "message", "script", "संदेश")):
                reply = (
                    f"बिल्कुल {first_name}! हिंदी में एक विनम्र कॉल स्क्रिप्ट सुझाव: "
                    f"\"नमस्ते, यह कॉलमेट एआई के माध्यम से {first_name} की ओर से एक रिमाइंडर है। कृपया समय मिलने पर संपर्क करें।\" "
                    f"आप इसे AI Composer में संपादित और स्वीकृत कर सकते हैं।"
                )
            else:
                reply = (
                    f"नमस्ते {first_name}! मैं कॉलमेट एआई 2.0 सहायक हूँ। "
                    f"आपके पास अभी {contacts_count} संपर्क और {upcoming_count} आगामी कॉल हैं। "
                    f"मैं हिंदी, कन्नड़ और अंग्रेज़ी में संदेश लिखने, कॉल शेड्यूल करने और आपकी प्राथमिकताओं को प्रबंधित करने में मदद कर सकता हूँ।"
                )
        else:
            if memory_candidate:
                reply = (
                    f"Got it, {first_name}. I prepared a memory draft: \"{memory_candidate['content']}\". "
                    f"Nothing is saved automatically—click Confirm & Save to Memory below if you want me to store it."
                )
            elif any(k in lowered for k in ("upcoming", "schedule", "next call", "calls")):
                if next_call:
                    reply = (
                        f"Hi {first_name}, you currently have {upcoming_count} upcoming scheduled call(s). "
                        f"Next up is {next_call['contact']} at {next_call['scheduled_time']} ({next_call['language'].upper()}). "
                        f"You can manage or reschedule it from Schedules."
                    )
                else:
                    reply = (
                        f"Hi {first_name}, you have no upcoming scheduled calls right now, and {contacts_count} saved contact(s). "
                        f"Ask me to help draft a script or open Schedules to book a new call."
                    )
            elif any(k in lowered for k in ("draft", "message", "script", "sms", "email")):
                reply = (
                    f"Here is a polite script draft you can refine in the Composer:\n\n"
                    f"\"Hello, this is a quick reminder from {first_name} via CallMate AI regarding our upcoming update. Please let us know a convenient time to connect.\"\n\n"
                    f"Note: All outgoing calls, SMS, and emails require your explicit confirmation before dispatch."
                )
            elif any(k in lowered for k in ("memory", "privacy", "transcript")):
                reply = (
                    f"Your Personal AI Memory stores only items you explicitly approve ({len(ctx['approved_memories'])} active). "
                    f"Private call transcripts are never stored automatically in AI memory."
                )
            else:
                reply = (
                    f"Hello {first_name}! I am your CallMate AI 2.0 Assistant. "
                    f"You have {contacts_count} contact(s) and {upcoming_count} upcoming scheduled call(s). "
                    f"Ask me in English, Hindi, or Kannada to check upcoming calls, draft spoken scripts, or manage your approved memories."
                )

        return {
            "reply": reply,
            "suggested_memory": memory_candidate,
            "suggested_actions": actions,
        }
