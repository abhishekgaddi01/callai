import json
import os
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, status, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from backend.app.api.deps import get_current_user
from backend.app.core.database import get_db
from backend.app.core.rate_limit import rate_limit_dependency
from backend.app.models.assistant import AssistantConversation, AssistantMessage
from backend.app.models.audio import AudioAsset
from backend.app.models.pending_action import PendingAction
from backend.app.models.user import User
from backend.app.schemas.audio import AudioAssetResponse, VoiceOptionResponse
from backend.app.services.assistant_service import AssistantService
from backend.app.services.storage_service import StorageService
from backend.app.services.voice_service import VoiceProviderError, VoiceService

router = APIRouter()

AVAILABLE_VOICES: List[VoiceOptionResponse] = [
    VoiceOptionResponse(
        id="alloy",
        name="Alloy (Neutral & Balanced)",
        gender="Neutral",
        language="en-IN / hi-IN",
        description="Clear, calm, and versatile for everyday reminders and formal calls."
    ),
    VoiceOptionResponse(
        id="echo",
        name="Echo (Warm & Authoritative)",
        gender="Male",
        language="en-IN / hi-IN",
        description="Confident and grounded, ideal for business confirmations."
    ),
    VoiceOptionResponse(
        id="shimmer",
        name="Shimmer (Bright & Friendly)",
        gender="Female",
        language="en-IN / hi-IN / kn-IN",
        description="Warm, upbeat, and polite, perfect for social and personal calls."
    ),
    VoiceOptionResponse(
        id="kannada_female",
        name="Kavya (Kannada Native)",
        gender="Female",
        language="kn-IN",
        description="Authentic Bengaluru Kannada pronunciation with natural cadence."
    ),
    VoiceOptionResponse(
        id="hindi_male",
        name="Aarav (Hindi Native)",
        gender="Male",
        language="hi-IN",
        description="Clear modern Hindi diction suitable for North Indian contacts."
    )
]

@router.get("/voices", response_model=List[VoiceOptionResponse])
async def list_available_voices():
    """Lists supported AI voices for text-to-speech calls."""
    return AVAILABLE_VOICES

@router.get("", response_model=List[AudioAssetResponse])
async def list_user_audio_assets(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(AudioAsset)
        .where(AudioAsset.user_id == current_user.id)
        .order_by(AudioAsset.created_at.desc())
    )
    return res.scalars().all()

@router.post("/upload", response_model=AudioAssetResponse, status_code=status.HTTP_201_CREATED)
async def upload_audio_recording(
    file: UploadFile = File(...),
    title: str = Form("Voice Recording"),
    is_user_recording: bool = Form(True),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    # Validate mime type
    valid_mimes = ["audio/wav", "audio/mpeg", "audio/mp3", "audio/webm", "audio/ogg", "audio/x-m4a"]
    if file.content_type not in valid_mimes:
        # Accept webm or wav from browser recorder
        if not file.filename.endswith((".wav", ".mp3", ".webm", ".m4a")):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Unsupported audio format: {file.content_type}. Please upload WAV, MP3, or WebM audio."
            )
            
    content = await file.read()
    if len(content) > 15 * 1024 * 1024: # 15 MB limit
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Audio file exceeds 15MB limit"
        )
        
    stored_path = await StorageService.save_audio_file(content, file.filename or "recording.wav")
    
    asset = AudioAsset(
        user_id=current_user.id,
        title=title,
        file_path=stored_path,
        file_size_bytes=len(content),
        duration_seconds=round(len(content) / 32000.0, 1), # Approximate
        mime_type=file.content_type or "audio/wav",
        is_synthetic_ai=not is_user_recording,
        is_user_recording=is_user_recording
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)
    return asset

@router.get("/{asset_id}/file")
async def stream_audio_file(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(AudioAsset).where(AudioAsset.id == asset_id, AudioAsset.user_id == current_user.id)
    )
    asset = res.scalars().first()
    if not asset or not os.path.exists(asset.file_path):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio file not found")
        
    return FileResponse(asset.file_path, media_type=asset.mime_type)

@router.delete("/{asset_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_audio_asset(
    asset_id: int,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    res = await db.execute(
        select(AudioAsset).where(AudioAsset.id == asset_id, AudioAsset.user_id == current_user.id)
    )
    asset = res.scalars().first()
    if not asset:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Audio asset not found")
        
    if os.path.exists(asset.file_path):
        try:
            os.remove(asset.file_path)
        except OSError:
            pass
            
    await db.delete(asset)
    await db.commit()
    return None


class SynthesizeSpeechRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4096)
    language: str = "en"
    voice: Optional[str] = None
    speed: float = Field(default=1.0, ge=0.25, le=4.0)
    title: Optional[str] = Field(default="Synthesized Speech", max_length=255)


@router.post("/transcribe")
async def transcribe_speech(
    file: UploadFile = File(...),
    language: Optional[str] = Form(None),
    current_user: User = Depends(get_current_user),
    _: None = Depends(rate_limit_dependency("voice_transcribe", max_requests=20, window_seconds=60)),
):
    """Transcribe spoken audio (English, Hindi, or Kannada) via configured STT provider."""
    raw = await file.read()
    if len(raw) > 25 * 1024 * 1024:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Audio exceeds 25MB limit.")
    try:
        return await VoiceService.transcribe_audio(
            file_bytes=raw,
            filename=file.filename or "audio.webm",
            content_type=file.content_type,
            language=language,
        )
    except VoiceProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.detail})


@router.post("/synthesize")
async def synthesize_speech(
    payload: SynthesizeSpeechRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("voice_synthesize", max_requests=20, window_seconds=60)),
):
    """Synthesize spoken MP3 audio and register an AudioAsset owned by the caller."""
    try:
        audio_bytes, meta = await VoiceService.synthesize_speech(
            text=payload.text,
            language=payload.language,
            voice=payload.voice or current_user.preferred_voice,
            speed=payload.speed,
        )
    except VoiceProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.detail})

    asset = AudioAsset(
        user_id=current_user.id,
        title=payload.title or f"TTS ({meta['language']})",
        file_path=meta["file_path"],
        file_size_bytes=len(audio_bytes),
        duration_seconds=round(max(len(payload.text) / 14.0, 0.5), 1),
        mime_type=meta["mime_type"],
        is_synthetic_ai=True,
        is_user_recording=False,
    )
    db.add(asset)
    await db.commit()
    await db.refresh(asset)

    return {
        "asset_id": asset.id,
        "stream_url": f"/api/v1/audio/{asset.id}/file",
        "voice_used": meta["voice_used"],
        "language": meta["language"],
        "provider": meta["provider"],
        "file_size_bytes": asset.file_size_bytes,
    }


@router.post("/voice-command")
async def process_voice_command(
    file: UploadFile = File(...),
    language: str = Form("en"),
    conversation_id: Optional[int] = Form(None),
    synthesize_reply: bool = Form(False),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
    _: None = Depends(rate_limit_dependency("voice_command", max_requests=20, window_seconds=60)),
):
    """Transcribe speech, route through AssistantService, and stage PendingAction if needed."""
    raw = await file.read()
    try:
        stt = await VoiceService.transcribe_audio(
            file_bytes=raw,
            filename=file.filename or "command.webm",
            content_type=file.content_type,
            language=language,
        )
    except VoiceProviderError as exc:
        raise HTTPException(status_code=exc.status_code, detail={"code": exc.code, "message": exc.detail})

    transcript_text = stt["text"]
    if not transcript_text:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No speech detected in audio.")

    conv = None
    if conversation_id is not None:
        conv_res = await db.execute(
            select(AssistantConversation).where(
                AssistantConversation.id == conversation_id,
                AssistantConversation.user_id == current_user.id,
            )
        )
        conv = conv_res.scalars().first()
        if not conv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conversation not found.")
    else:
        conv = AssistantConversation(
            user_id=current_user.id,
            title=transcript_text[:48] + ("..." if len(transcript_text) > 48 else ""),
            language=stt.get("language") or language,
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
        content=transcript_text,
        language=stt.get("language") or language,
        voice_used="whisper-1",
        response_status="completed",
    )
    db.add(user_msg)

    ai_result = await AssistantService.generate_reply(
        db=db,
        current_user=current_user,
        history=history,
        user_message=transcript_text,
        language=stt.get("language") or language,
    )

    pending_obj = None
    pending_spec = ai_result.get("pending_action_spec")
    if pending_spec:
        pending_obj = PendingAction(
            user_id=current_user.id,
            conversation_id=conv.id,
            action_type=pending_spec["action_type"],
            status="PENDING_CONFIRMATION",
            title=pending_spec["title"],
            description=pending_spec.get("description"),
            payload_json=json.dumps(pending_spec.get("payload") or {}),
        )
        db.add(pending_obj)

    assistant_msg = AssistantMessage(
        conversation_id=conv.id,
        user_id=current_user.id,
        role="assistant",
        content=ai_result["reply"],
        language=ai_result.get("detected_language") or language,
        voice_used=current_user.preferred_voice or "alloy",
        response_status="completed",
    )
    db.add(assistant_msg)
    await db.commit()
    if pending_obj is not None:
        await db.refresh(pending_obj)

    tts_asset_info = None
    if synthesize_reply:
        try:
            tts_bytes, tts_meta = await VoiceService.synthesize_speech(
                text=ai_result["reply"],
                language=ai_result.get("detected_language") or language,
                voice=current_user.preferred_voice,
            )
            tts_asset = AudioAsset(
                user_id=current_user.id,
                title="Assistant Voice Reply",
                file_path=tts_meta["file_path"],
                file_size_bytes=len(tts_bytes),
                duration_seconds=round(max(len(ai_result["reply"]) / 14.0, 0.5), 1),
                mime_type=tts_meta["mime_type"],
                is_synthetic_ai=True,
                is_user_recording=False,
            )
            db.add(tts_asset)
            await db.commit()
            await db.refresh(tts_asset)
            tts_asset_info = {"asset_id": tts_asset.id, "stream_url": f"/api/v1/audio/{tts_asset.id}/file"}
        except VoiceProviderError as exc:
            tts_asset_info = {"error_code": exc.code, "error": exc.detail}

    return {
        "conversation_id": conv.id,
        "transcript": stt,
        "reply": ai_result["reply"],
        "detected_intent": ai_result.get("detected_intent"),
        "pending_action": (
            {
                "id": pending_obj.id,
                "action_type": pending_obj.action_type,
                "status": pending_obj.status,
                "title": pending_obj.title,
            }
            if pending_obj
            else None
        ),
        "tts": tts_asset_info,
    }
