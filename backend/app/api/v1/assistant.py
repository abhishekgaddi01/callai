import json
from typing import List
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select, func
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.assistant import AssistantConversation, AssistantMessage
from backend.app.models.pending_action import PendingAction
from backend.app.models.user import User
from backend.app.schemas.assistant import (
    AssistantChatRequest,
    AssistantChatResponse,
    AssistantConversationCreate,
    AssistantConversationResponse,
    AssistantMessageResponse,
    PendingActionSummary,
    SuggestedMemoryCandidate,
    AssistantActionLink,
)
from backend.app.services.ai_service import AIService
from backend.app.services.assistant_service import AssistantService

router = APIRouter()


@router.get("/health")
async def get_ai_provider_health(
    probe: bool = False,
    current_user: User = Depends(get_current_user),
):
    """Return AI provider health diagnostics (and optionally probe OpenAI live)."""
    if probe:
        return await AIService.probe_openai_health()
    return AIService.get_provider_health()


@router.get("/conversations", response_model=List[AssistantConversationResponse])
async def list_conversations(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    """List assistant conversation threads owned by the authenticated user."""
    res = await db.execute(
        select(AssistantConversation)
        .where(AssistantConversation.user_id == current_user.id)
        .order_by(AssistantConversation.updated_at.desc())
    )
    conversations = res.scalars().all()

    output: List[AssistantConversationResponse] = []
    for conv in conversations:
        cnt_res = await db.execute(
            select(func.count(AssistantMessage.id)).where(AssistantMessage.conversation_id == conv.id)
        )
        last_res = await db.execute(
            select(AssistantMessage)
            .where(AssistantMessage.conversation_id == conv.id)
            .order_by(AssistantMessage.created_at.desc())
            .limit(1)
        )
        last_msg = last_res.scalars().first()
        preview = None
        if last_msg and last_msg.content:
            preview = (last_msg.content[:80] + "...") if len(last_msg.content) > 80 else last_msg.content
        output.append(
            AssistantConversationResponse(
                id=conv.id,
                title=conv.title,
                language=conv.language,
                message_count=cnt_res.scalar() or 0,
                last_message_preview=preview,
                created_at=conv.created_at,
                updated_at=conv.updated_at,
            )
        )
    return output


@router.post("/conversations", response_model=AssistantConversationResponse, status_code=status.HTTP_201_CREATED)
async def create_conversation(
    payload: AssistantConversationCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv = AssistantConversation(
        user_id=current_user.id,
        title=(payload.title or "New Assistant Chat").strip() or "New Assistant Chat",
        language=payload.language,
    )
    db.add(conv)
    await db.commit()
    await db.refresh(conv)
    return AssistantConversationResponse(
        id=conv.id,
        title=conv.title,
        language=conv.language,
        message_count=0,
        last_message_preview=None,
        created_at=conv.created_at,
        updated_at=conv.updated_at,
    )


@router.get("/conversations/{conversation_id}/messages", response_model=List[AssistantMessageResponse])
async def get_conversation_messages(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv_res = await db.execute(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.user_id == current_user.id,
        )
    )
    conv = conv_res.scalars().first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")

    msg_res = await db.execute(
        select(AssistantMessage)
        .where(
            AssistantMessage.conversation_id == conv.id,
            AssistantMessage.user_id == current_user.id,
        )
        .order_by(AssistantMessage.created_at.asc())
    )
    return msg_res.scalars().all()


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    conv_res = await db.execute(
        select(AssistantConversation).where(
            AssistantConversation.id == conversation_id,
            AssistantConversation.user_id == current_user.id,
        )
    )
    conv = conv_res.scalars().first()
    if not conv:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    await db.delete(conv)
    await db.commit()
    return None


@router.post("/chat", response_model=AssistantChatResponse)
async def send_chat_message(
    payload: AssistantChatRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("assistant_chat", max_requests=30, window_seconds=60)),
):
    """Process a natural-language user message and return a persisted multilingual AI reply."""
    text = payload.message.strip()
    if not text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Message cannot be empty.")

    conv = None
    if payload.conversation_id is not None:
        conv_res = await db.execute(
            select(AssistantConversation).where(
                AssistantConversation.id == payload.conversation_id,
                AssistantConversation.user_id == current_user.id,
            )
        )
        conv = conv_res.scalars().first()
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    else:
        title_preview = text[:48] + ("..." if len(text) > 48 else "")
        conv = AssistantConversation(
            user_id=current_user.id,
            title=title_preview,
            language=payload.language,
        )
        db.add(conv)
        await db.commit()
        await db.refresh(conv)

    hist_res = await db.execute(
        select(AssistantMessage)
        .where(
            AssistantMessage.conversation_id == conv.id,
            AssistantMessage.user_id == current_user.id,
        )
        .order_by(AssistantMessage.created_at.asc())
    )
    history = hist_res.scalars().all()

    user_msg = AssistantMessage(
        conversation_id=conv.id,
        user_id=current_user.id,
        role="user",
        content=text,
        language=payload.language,
        voice_used=payload.voice_used if payload.voice_mode else None,
        response_status="completed",
    )
    db.add(user_msg)

    ai_result = await AssistantService.generate_reply(
        db=db,
        current_user=current_user,
        history=history,
        user_message=text,
        language=payload.language,
    )

    suggested_memory = ai_result.get("suggested_memory")
    suggested_actions = ai_result.get("suggested_actions") or []
    pending_spec = ai_result.get("pending_action_spec")

    pending_action_obj = None
    if pending_spec:
        pending_action_obj = PendingAction(
            user_id=current_user.id,
            conversation_id=conv.id,
            action_type=pending_spec["action_type"],
            status="PENDING_CONFIRMATION",
            title=pending_spec["title"],
            description=pending_spec.get("description"),
            payload_json=json.dumps(pending_spec.get("payload") or {}),
        )
        db.add(pending_action_obj)

    detected_lang = ai_result.get("detected_language") or payload.language
    assistant_msg = AssistantMessage(
        conversation_id=conv.id,
        user_id=current_user.id,
        role="assistant",
        content=ai_result["reply"],
        language=detected_lang,
        voice_used=payload.voice_used or current_user.preferred_voice or "alloy",
        response_status="completed",
        metadata_json=json.dumps({
            "suggested_memory": suggested_memory,
            "suggested_actions": suggested_actions,
            "detected_intent": ai_result.get("detected_intent"),
            "provider_used": ai_result.get("provider_used"),
        }),
    )
    db.add(assistant_msg)
    conv.language = detected_lang
    if conv.title == "New Assistant Chat" and not history:
        conv.title = text[:48] + ("..." if len(text) > 48 else "")

    await db.commit()
    await db.refresh(user_msg)
    await db.refresh(assistant_msg)
    await db.refresh(conv)
    if pending_action_obj is not None:
        await db.refresh(pending_action_obj)

    return AssistantChatResponse(
        conversation_id=conv.id,
        conversation_title=conv.title,
        user_message=user_msg,
        assistant_message=assistant_msg,
        response_status="completed",
        suggested_memory=SuggestedMemoryCandidate(**suggested_memory) if suggested_memory else None,
        suggested_actions=[AssistantActionLink(**a) for a in suggested_actions],
        detected_intent=ai_result.get("detected_intent"),
        detected_language=detected_lang,
        provider_used=ai_result.get("provider_used"),
        pending_action=PendingActionSummary.model_validate(pending_action_obj) if pending_action_obj else None,
    )
