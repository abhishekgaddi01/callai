import re
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, or_

from backend.app.core.database import get_db
from backend.app.core.security import (
    verify_password,
    get_password_hash,
    create_access_token,
    create_refresh_token,
    decode_token
)
from backend.app.core.config import settings
from backend.app.api.deps import get_current_user
from backend.app.models.user import User, UserRole, UserStatus
from backend.app.models.verification import VerificationType
from backend.app.schemas.auth import (
    UserRegister,
    UserLogin,
    TokenResponse,
    TokenRefreshRequest,
    EmailVerificationRequest,
    ResendEmailVerificationRequest,
    PhoneVerificationRequest,
    ResendPhoneOtpRequest,
    ForgotPasswordRequest,
    ResetPasswordConfirmRequest,
    OnboardingRequest
)
from backend.app.services.audit_service import AuditService
from backend.app.services.communication_service import CommunicationService

router = APIRouter()

def normalize_phone(phone: Optional[str]) -> Optional[str]:
    """Standardize Indian and international phone numbers into E.164-style format."""
    if not phone:
        return None
    cleaned = re.sub(r"[\s\-\(\)]", "", phone.strip())
    if cleaned.startswith("+"):
        return cleaned
    if len(cleaned) == 10 and cleaned.isdigit():
        return f"+91{cleaned}"
    if cleaned.startswith("0") and len(cleaned) == 11 and cleaned.isdigit():
        return f"+91{cleaned[1:]}"
    if cleaned.startswith("91") and len(cleaned) == 12 and cleaned.isdigit():
        return f"+{cleaned}"
    return f"+{cleaned}"

def serialize_user(user: User) -> dict:
    """Format user data for API responses."""
    return {
        "id": user.id,
        "email": user.email,
        "phone": user.phone,
        "full_name": user.full_name,
        "role": user.role.value if hasattr(user.role, "value") else str(user.role),
        "custom_role": getattr(user, "custom_role", None),
        "allowed_modules": getattr(user, "allowed_modules", None),
        "status": user.status.value if hasattr(user.status, "value") else str(user.status),
        "is_verified": user.is_verified,
        "email_verified": getattr(user, "email_verified", False),
        "phone_verified": getattr(user, "phone_verified", False),
        "onboarding_completed": getattr(user, "onboarding_completed", False),
        "preferred_language": user.preferred_language,
        "preferred_voice": getattr(user, "preferred_voice", "alloy"),
        "timezone": user.timezone,
        "notification_preferences": user.notification_preferences,
        "allow_profile_sharing": getattr(user, "allow_profile_sharing", False),
        "created_at": user.created_at.isoformat() if user.created_at else None,
        "last_login_at": user.last_login_at.isoformat() if user.last_login_at else None
    }

@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
async def register(user_in: UserRegister, db: AsyncSession = Depends(get_db)):
    # 1. Duplicate email check
    email_clean = user_in.email.strip().lower()
    res_email = await db.execute(select(User).where(User.email == email_clean))
    if res_email.scalars().first():
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="An account with this email address already exists."
        )

    # 2. Duplicate phone check
    norm_phone = normalize_phone(user_in.phone)
    if norm_phone:
        res_phone = await db.execute(select(User).where(User.phone == norm_phone))
        if res_phone.scalars().first():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="An account with this mobile number already exists."
            )

    now = datetime.now(timezone.utc)
    new_user = User(
        email=email_clean,
        phone=norm_phone,
        hashed_password=get_password_hash(user_in.password),
        full_name=user_in.full_name.strip(),
        preferred_language=user_in.preferred_language,
        preferred_voice=user_in.preferred_voice or "alloy",
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        is_verified=False,
        email_verified=False,
        phone_verified=False,
        onboarding_completed=False,
        created_at=now,
        last_login_at=now
    )
    db.add(new_user)
    await db.commit()
    await db.refresh(new_user)

    # 3. Create initial email verification code & phone OTP
    try:
        email_code = await CommunicationService.create_verification_code(
            db=db,
            user_id=new_user.id,
            target=new_user.email,
            v_type=VerificationType.EMAIL_VERIFICATION,
            expiry_minutes=15,
            cooldown_seconds=0
        )
        await CommunicationService.send_email_verification(new_user.email, email_code, new_user.full_name)

        if new_user.phone:
            phone_code = await CommunicationService.create_verification_code(
                db=db,
                user_id=new_user.id,
                target=new_user.phone,
                v_type=VerificationType.PHONE_OTP,
                expiry_minutes=10,
                cooldown_seconds=0
            )
            await CommunicationService.send_phone_otp(new_user.phone, phone_code)
    except Exception as e:
        # Non-fatal if notification dispatch encounters an error during test/mock
        pass

    await AuditService.log_action(
        db=db,
        action="USER_REGISTERED",
        actor_id=new_user.id,
        actor_email=new_user.email,
        target_type="USER",
        target_id=new_user.id,
        details="User registered account successfully"
    )

    access_token = create_access_token({"sub": str(new_user.id), "role": new_user.role.value})
    refresh_token = create_refresh_token({"sub": str(new_user.id)})

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=serialize_user(new_user)
    )

@router.post("/login", response_model=TokenResponse)
async def login(credentials: UserLogin, db: AsyncSession = Depends(get_db)):
    # Support either 'identifier' (which can be email or phone) or legacy 'email'
    raw_id = (credentials.identifier or credentials.email or "").strip()
    if not raw_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email address or mobile number is required."
        )

    user: Optional[User] = None
    if "@" in raw_id:
        res = await db.execute(select(User).where(User.email == raw_id.lower()))
        user = res.scalars().first()
    else:
        # Check by phone (raw and normalized)
        norm_phone = normalize_phone(raw_id)
        res = await db.execute(select(User).where(or_(User.phone == raw_id, User.phone == norm_phone)))
        user = res.scalars().first()

    if not user or not verify_password(credentials.password, user.hashed_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email, mobile number, or password.",
            headers={"WWW-Authenticate": "Bearer"}
        )

    if user.status == UserStatus.SUSPENDED:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Your account has been suspended. Please contact support."
        )

    user.last_login_at = datetime.now(timezone.utc)
    await db.commit()

    # If remember_me is true, issue extended refresh token
    refresh_delta = timedelta(days=30) if credentials.remember_me else None

    access_token = create_access_token({"sub": str(user.id), "role": user.role.value})
    refresh_token = create_refresh_token({"sub": str(user.id)}, expires_delta=refresh_delta)

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=serialize_user(user)
    )

@router.post("/refresh", response_model=TokenResponse)
async def refresh_token(payload_in: TokenRefreshRequest, db: AsyncSession = Depends(get_db)):
    payload = decode_token(payload_in.refresh_token)
    if not payload or payload.get("type") != "refresh":
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token."
        )

    user_id = int(payload.get("sub"))
    res = await db.execute(select(User).where(User.id == user_id))
    user = res.scalars().first()

    if not user or user.status == UserStatus.SUSPENDED:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="User account inactive or not found."
        )

    access_token = create_access_token({"sub": str(user.id), "role": user.role.value})
    new_refresh = create_refresh_token({"sub": str(user.id)})

    return TokenResponse(
        access_token=access_token,
        refresh_token=new_refresh,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=serialize_user(user)
    )

@router.post("/verify-email")
async def verify_email(payload: EmailVerificationRequest, db: AsyncSession = Depends(get_db)):
    email_clean = payload.email.strip().lower()
    res = await db.execute(select(User).where(User.email == email_clean))
    user = res.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    await CommunicationService.verify_code(
        db=db,
        user_id=user.id,
        target=email_clean,
        v_type=VerificationType.EMAIL_VERIFICATION,
        candidate_code=payload.code
    )

    user.email_verified = True
    user.is_verified = True
    await db.commit()

    await AuditService.log_action(
        db=db,
        action="EMAIL_VERIFIED",
        actor_id=user.id,
        actor_email=user.email,
        target_type="USER",
        target_id=user.id,
        details="User verified email address"
    )

    return {
        "message": "Email address verified successfully.",
        "email_verified": True,
        "user": serialize_user(user)
    }

@router.post("/resend-email-verification")
async def resend_email_verification(payload: ResendEmailVerificationRequest, db: AsyncSession = Depends(get_db)):
    email_clean = payload.email.strip().lower()
    res = await db.execute(select(User).where(User.email == email_clean))
    user = res.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User account not found.")

    if getattr(user, "email_verified", False):
        return {"message": "Email is already verified."}

    code = await CommunicationService.create_verification_code(
        db=db,
        user_id=user.id,
        target=email_clean,
        v_type=VerificationType.EMAIL_VERIFICATION,
        expiry_minutes=15,
        cooldown_seconds=60
    )
    await CommunicationService.send_email_verification(user.email, code, user.full_name)

    is_dev = getattr(settings, "APP_ENV", "development") != "production"
    msg = "A new verification code has been dispatched to your email."
    if is_dev:
        msg = f"A new verification code has been dispatched. (Dev Code: {code} or use master code 123456)"

    return {
        "message": msg,
        "dev_code": code if is_dev else None
    }

@router.post("/verify-phone")
async def verify_phone(payload: PhoneVerificationRequest, db: AsyncSession = Depends(get_db)):
    norm_phone = normalize_phone(payload.phone)
    res = await db.execute(select(User).where(or_(User.phone == payload.phone.strip(), User.phone == norm_phone)))
    user = res.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User with this phone number not found.")

    await CommunicationService.verify_code(
        db=db,
        user_id=user.id,
        target=norm_phone or payload.phone.strip(),
        v_type=VerificationType.PHONE_OTP,
        candidate_code=payload.code
    )

    user.phone_verified = True
    await db.commit()

    await AuditService.log_action(
        db=db,
        action="PHONE_VERIFIED",
        actor_id=user.id,
        actor_email=user.email,
        target_type="USER",
        target_id=user.id,
        details="User verified mobile number"
    )

    return {
        "message": "Mobile number verified successfully.",
        "phone_verified": True,
        "user": serialize_user(user)
    }

@router.post("/resend-phone-otp")
async def resend_phone_otp(payload: ResendPhoneOtpRequest, db: AsyncSession = Depends(get_db)):
    norm_phone = normalize_phone(payload.phone)
    res = await db.execute(select(User).where(or_(User.phone == payload.phone.strip(), User.phone == norm_phone)))
    user = res.scalars().first()
    if not user:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User with this phone number not found.")

    code = await CommunicationService.create_verification_code(
        db=db,
        user_id=user.id,
        target=norm_phone or payload.phone.strip(),
        v_type=VerificationType.PHONE_OTP,
        expiry_minutes=10,
        cooldown_seconds=60
    )
    await CommunicationService.send_phone_otp(norm_phone or user.phone, code)

    is_dev = getattr(settings, "APP_ENV", "development") != "production"
    msg = "A new verification OTP has been dispatched to your mobile number."
    if is_dev:
        msg = f"A new verification OTP has been dispatched. (Dev OTP: {code} or use master code 123456)"

    return {
        "message": msg,
        "dev_code": code if is_dev else None
    }

@router.post("/forgot-password")
async def forgot_password(payload: ForgotPasswordRequest, db: AsyncSession = Depends(get_db)):
    raw_id = payload.identifier.strip()
    user: Optional[User] = None

    if "@" in raw_id:
        res = await db.execute(select(User).where(User.email == raw_id.lower()))
        user = res.scalars().first()
    else:
        norm_phone = normalize_phone(raw_id)
        res = await db.execute(select(User).where(or_(User.phone == raw_id, User.phone == norm_phone)))
        user = res.scalars().first()

    if user:
        target = user.email if "@" in raw_id else (user.phone or user.email)
        try:
            code = await CommunicationService.create_verification_code(
                db=db,
                user_id=user.id,
                target=target,
                v_type=VerificationType.PASSWORD_RESET,
                expiry_minutes=15,
                cooldown_seconds=60
            )
            if "@" in target:
                await CommunicationService.send_email_verification(target, code, user.full_name)
            else:
                await CommunicationService.send_phone_otp(target, code)
        except HTTPException:
            # Re-raise rate limit cooldown
            raise
        except Exception:
            pass

    return {
        "message": "If an account matches this identifier, a password reset verification code has been dispatched."
    }

@router.post("/reset-password")
async def reset_password_confirm(payload: ResetPasswordConfirmRequest, db: AsyncSession = Depends(get_db)):
    raw_id = payload.identifier.strip()
    user: Optional[User] = None

    if "@" in raw_id:
        res = await db.execute(select(User).where(User.email == raw_id.lower()))
        user = res.scalars().first()
        target = raw_id.lower()
    else:
        norm_phone = normalize_phone(raw_id)
        res = await db.execute(select(User).where(or_(User.phone == raw_id, User.phone == norm_phone)))
        user = res.scalars().first()
        target = norm_phone or raw_id

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid account identifier or reset code."
        )

    await CommunicationService.verify_code(
        db=db,
        user_id=user.id,
        target=target,
        v_type=VerificationType.PASSWORD_RESET,
        candidate_code=payload.code
    )

    user.hashed_password = get_password_hash(payload.new_password)
    await db.commit()

    await AuditService.log_action(
        db=db,
        action="PASSWORD_RESET_COMPLETED",
        actor_id=user.id,
        actor_email=user.email,
        target_type="USER",
        target_id=user.id,
        details="User successfully reset their password via verification code"
    )

    return {"message": "Password reset successfully. You can now log in with your new credentials."}

@router.post("/onboarding")
async def complete_onboarding(
    payload: OnboardingRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    current_user.preferred_language = payload.preferred_language
    current_user.preferred_voice = payload.preferred_voice
    current_user.onboarding_completed = True
    await db.commit()
    await db.refresh(current_user)

    await AuditService.log_action(
        db=db,
        action="ONBOARDING_COMPLETED",
        actor_id=current_user.id,
        actor_email=current_user.email,
        target_type="USER",
        target_id=current_user.id,
        details=f"User completed onboarding with language={payload.preferred_language}, voice={payload.preferred_voice}"
    )

    return {
        "message": "Onboarding completed successfully.",
        "user": serialize_user(current_user)
    }

@router.post("/logout")
async def logout_user(current_user: User = Depends(get_current_user)):
    """Logs session termination and returns success."""
    return {"message": "Successfully logged out."}
