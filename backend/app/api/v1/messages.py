from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.models.user import User
from backend.app.models.message import Message
from backend.app.schemas.message import (
    MessageCreate,
    MessageUpdate,
    MessageResponse,
    AISuggestionRequest,
    AISuggestionResponse
)
from backend.app.services.ai_service import AIService

router = APIRouter()

@router.post("/ai-suggest", response_model=AISuggestionResponse)
async def get_ai_message_suggestion(
    req: AISuggestionRequest,
    current_user: User = Depends(get_current_user)
):
    """
    AI message assistant that suggests refined, tone-adjusted messages
    in Kannada, Hindi, or English.
    """
    suggestion = await AIService.generate_message_suggestion(
        intent=req.intent_description,
        language=req.target_language,
        tone=req.tone,
        recipient_name=req.recipient_name or ""
    )
    return AISuggestionResponse(**suggestion)

@router.get("", response_model=List[MessageResponse])
async def list_messages(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Message)
        .where(Message.user_id == current_user.id)
        .order_by(Message.updated_at.desc())
    )
    return res.scalars().all()

@router.post("", response_model=MessageResponse, status_code=status.HTTP_201_CREATED)
async def create_message(
    msg_in: MessageCreate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    msg = Message(
        user_id=current_user.id,
        title=msg_in.title,
        content=msg_in.content,
        language=msg_in.language,
        tone=msg_in.tone,
        is_ai_generated=msg_in.is_ai_generated,
        is_approved_by_user=msg_in.is_approved_by_user,
        original_prompt=msg_in.original_prompt
    )
    db.add(msg)
    await db.commit()
    await db.refresh(msg)
    return msg

@router.get("/{message_id}", response_model=MessageResponse)
async def get_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Message).where(Message.id == message_id, Message.user_id == current_user.id)
    )
    msg = res.scalars().first()
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message template not found")
    return msg

@router.put("/{message_id}", response_model=MessageResponse)
async def update_message(
    message_id: int,
    msg_in: MessageUpdate,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Message).where(Message.id == message_id, Message.user_id == current_user.id)
    )
    msg = res.scalars().first()
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
        
    if msg_in.title is not None:
        msg.title = msg_in.title
    if msg_in.content is not None:
        msg.content = msg_in.content
    if msg_in.language is not None:
        msg.language = msg_in.language
    if msg_in.tone is not None:
        msg.tone = msg_in.tone
    if msg_in.is_approved_by_user is not None:
        msg.is_approved_by_user = msg_in.is_approved_by_user
        
    await db.commit()
    await db.refresh(msg)
    return msg

@router.delete("/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_message(
    message_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(Message).where(Message.id == message_id, Message.user_id == current_user.id)
    )
    msg = res.scalars().first()
    if not msg:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Message not found")
    await db.delete(msg)
    await db.commit()
    return None
