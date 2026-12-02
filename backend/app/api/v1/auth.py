import logging
import re
from datetime import datetime, timezone, timedelta
from typing import Optional
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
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

logger = logging.getLogger(__name__)
router = APIRouter()

def normalize_phone(phone: Optional[str]) -> Optional[str]:
    """Standardize Indian and international phone numbers into E.164-style format."""
    if not phone:
        return None
    cleaned = re.sub(r"[\s\-\(\)]", "", phone.strip())
    if not cleaned:
        return None
    if cleaned.startswith("+"):
        return cleaned if len(cleaned) > 1 else None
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
async def register(
    user_in: UserRegister,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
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
        logger.warning(f"Failed to dispatch initial verification code: {e}")

    await AuditService.log_action(
        db=db,
        action="USER_REGISTERED",
        actor_id=new_user.id,
        actor_email=new_user.email,
        target_type="USER",
        target_id=str(new_user.id),
        details="User registered account successfully"
    )

    access_token = create_access_token({"sub": str(new_user.id), "role": new_user.role.value})
    refresh_token = create_refresh_token({"sub": str(new_user.id)})

    client_ip = request.client.host if request.client else None
    background_tasks.add_task(
        CommunicationService.notify_superadmin_auth_event,
        event_type="REGISTER",
        user_email=new_user.email,
        full_name=new_user.full_name,
        user_phone=new_user.phone,
        user_role=new_user.role.value,
        ip_address=client_ip,
    )

    return TokenResponse(
        access_token=access_token,
        refresh_token=refresh_token,
        expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
        user=serialize_user(new_user)
    )

@router.post("/login", response_model=TokenResponse)
async def login(
    credentials: UserLogin,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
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
    await db.refresh(user)

    # If remember_me is true, issue extended refresh token
    refresh_delta = timedelta(days=30) if credentials.remember_me else None

    access_token = create_access_token({"sub": str(user.id), "role": user.role.value})
    refresh_token = create_refresh_token({"sub": str(user.id)}, expires_delta=refresh_delta)

    client_ip = request.client.host if request.client else None
    background_tasks.add_task(
        CommunicationService.notify_superadmin_auth_event,
        event_type="LOGIN",
        user_email=user.email,
        full_name=user.full_name,
        user_phone=user.phone,
        user_role=user.role.value,
        ip_address=client_ip,
    )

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

    user_id_str = payload.get("sub")
    if not user_id_str:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token."
        )
    try:
        user_id = int(user_id_str)
    except (TypeError, ValueError):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid refresh token."
        )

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
    await db.refresh(user)

    await AuditService.log_action(
        db=db,
        action="EMAIL_VERIFIED",
        actor_id=user.id,
        actor_email=user.email,
        target_type="USER",
        target_id=str(user.id),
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

    is_dev = getattr(settings, "APP_ENV", "development") != "production"
    code = await CommunicationService.create_verification_code(
        db=db,
        user_id=user.id,
        target=email_clean,
        v_type=VerificationType.EMAIL_VERIFICATION,
        expiry_minutes=15,
        cooldown_seconds=0 if is_dev else 60
    )
    await CommunicationService.send_email_verification(user.email, code, user.full_name)

    msg = "A new verification code has been dispatched to your email."
    if is_dev:
        msg = f"A new verification code has been dispatched to your email. (Verification Code: {code})"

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

    target_phone = user.phone or norm_phone or payload.phone.strip()
    from backend.app.integrations.twilio import TwilioVerifyClient

    if TwilioVerifyClient.is_configured():
        check_res = await TwilioVerifyClient.check_sms_verification(target_phone, payload.code)
        if not check_res.get("approved"):
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Incorrect verification code. Please check the SMS OTP and try again."
            )
    else:
        await CommunicationService.verify_code(
            db=db,
            user_id=user.id,
            target=target_phone,
            v_type=VerificationType.PHONE_OTP,
            candidate_code=payload.code
        )

    user.phone_verified = True
    await db.commit()
    await db.refresh(user)

    await AuditService.log_action(
        db=db,
        action="PHONE_VERIFIED",
        actor_id=user.id,
        actor_email=user.email,
        target_type="USER",
        target_id=str(user.id),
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

    is_dev = getattr(settings, "APP_ENV", "development") != "production"
    target_phone = user.phone or norm_phone or payload.phone.strip()
    code = await CommunicationService.create_verification_code(
        db=db,
        user_id=user.id,
        target=target_phone,
        v_type=VerificationType.PHONE_OTP,
        expiry_minutes=10,
        cooldown_seconds=0 if is_dev else 60
    )
    await CommunicationService.send_phone_otp(target_phone, code)

    from backend.app.integrations.twilio import TwilioVerifyClient
    use_twilio_verify = TwilioVerifyClient.is_configured()

    msg = "A new verification OTP has been dispatched to your mobile number."
    if is_dev and not use_twilio_verify:
        msg = f"A new verification OTP has been dispatched to your mobile number. (OTP: {code})"

    return {
        "message": msg,
        "dev_code": code if (is_dev and not use_twilio_verify) else None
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
        is_dev = getattr(settings, "APP_ENV", "development") != "production"
        try:
            code = await CommunicationService.create_verification_code(
                db=db,
                user_id=user.id,
                target=target,
                v_type=VerificationType.PASSWORD_RESET,
                expiry_minutes=15,
                cooldown_seconds=0 if is_dev else 60
            )
            if "@" in target:
                await CommunicationService.send_email_verification(
                    target, code, user.full_name, purpose="password_reset"
                )
            else:
                await CommunicationService.send_phone_otp(target, code)
        except HTTPException:
            # Re-raise rate limit cooldown
            raise
        except Exception as e:
            logger.warning(f"Failed to dispatch password reset code: {e}")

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
    else:
        norm_phone = normalize_phone(raw_id)
        res = await db.execute(select(User).where(or_(User.phone == raw_id, User.phone == norm_phone)))
        user = res.scalars().first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid account identifier or reset code."
        )

    target = user.email if "@" in raw_id else (user.phone or user.email)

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
        target_id=str(user.id),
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
        target_id=str(current_user.id),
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
