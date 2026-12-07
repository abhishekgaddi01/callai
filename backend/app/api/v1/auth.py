import hashlib
import json
import secrets
import logging
import re
import httpx
from backend.app.models.google_oauth_ticket import GoogleOAuthTicket
from backend.app.models.contact import Contact
from backend.app.schemas.contact import ContactCreate
from datetime import datetime, timezone, timedelta
from typing import Optional
from urllib.parse import urlparse
from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, Request, status
from fastapi.responses import HTMLResponse
from authlib.integrations.starlette_client import OAuth
from itsdangerous import URLSafeTimedSerializer, BadSignature, SignatureExpired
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
# Google OAuth configuration
oauth = OAuth()

oauth.register(
    name="google",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={
        "scope": "openid email profile"
    }
)
oauth.register(
    name="google_contacts",
    client_id=settings.GOOGLE_CLIENT_ID,
    client_secret=settings.GOOGLE_CLIENT_SECRET,
    server_metadata_url="https://accounts.google.com/.well-known/openid-configuration",
    client_kwargs={
        "scope": "https://www.googleapis.com/auth/contacts.readonly"
    }
)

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


def _allowed_frontend_origin(request: Request) -> str:
    """Resolve the validated frontend origin for postMessage popup handoff."""
    default_origin = settings.FRONTEND_URL.rstrip("/")
    allowed = {o.rstrip("/") for o in settings.BACKEND_CORS_ORIGINS} | {default_origin}
    referer = request.headers.get("referer") or request.headers.get("origin") or ""
    if referer:
        parsed = urlparse(referer)
        candidate = f"{parsed.scheme}://{parsed.netloc}".rstrip("/")
        if candidate in allowed:
            return candidate
    return default_origin


def _google_popup_response(
    payload: dict,
    title: str,
    status_message: str,
    fallback_message: str,
    target_origin: Optional[str] = None,
    status_code: int = 200,
) -> HTMLResponse:
    """Return an HTML page that delivers Google OAuth results to the opener window."""
    safe_payload = json.dumps(payload).replace("<", "\\u003c")
    frontend_origin = (target_origin or settings.FRONTEND_URL).rstrip("/")
    html = f"""<!DOCTYPE html>
<html>
<head>
    <title>{title}</title>
</head>
<body>
    <p>{status_message}</p>
    <script>
        const payload = {safe_payload};
        if (window.opener && !window.opener.closed) {{
            window.opener.postMessage(payload, {json.dumps(frontend_origin)});
            window.close();
        }} else {{
            document.body.innerText = payload.error || {json.dumps(fallback_message)};
        }}
    </script>
</body>
</html>"""
    return HTMLResponse(content=html, status_code=status_code)


@router.get("/google/login")
async def google_login(request: Request):
    """Redirect user to Google OAuth consent screen for sign-in."""
    if not settings.GOOGLE_CLIENT_ID or not settings.GOOGLE_CLIENT_SECRET:
        raise HTTPException(
            status_code=503,
            detail="Google login is not configured."
        )

    request.session["google_login_frontend_origin"] = _allowed_frontend_origin(request)
    return await oauth.google.authorize_redirect(
        request,
        settings.GOOGLE_REDIRECT_URI
    )


@router.get("/google/callback")
async def google_callback(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    """Handle Google OAuth sign-in callback and post tokens back to the frontend popup."""
    target_origin = request.session.pop(
        "google_login_frontend_origin",
        settings.FRONTEND_URL.rstrip("/")
    )
    try:
        token = await oauth.google.authorize_access_token(request)
        google_user = token.get("userinfo")

        if not google_user:
            raise HTTPException(
                status_code=400,
                detail="Could not retrieve Google account information."
            )

        email = google_user.get("email", "").strip().lower()
        if not email or not google_user.get("email_verified"):
            raise HTTPException(
                status_code=400,
                detail="A verified Google email address is required."
            )

        result = await db.execute(select(User).where(User.email == email))
        user = result.scalars().first()

        if user:
            if user.status == UserStatus.SUSPENDED:
                raise HTTPException(
                    status_code=403,
                    detail="Your account has been suspended."
                )
            if not user.email_verified:
                raise HTTPException(
                    status_code=403,
                    detail="Verify your existing account email first."
                )
        else:
            user = User(
                email=email,
                full_name=google_user.get("name") or email.split("@")[0],
                hashed_password=get_password_hash(secrets.token_urlsafe(32)),
                role=UserRole.USER,
                status=UserStatus.ACTIVE,
                is_verified=True,
                email_verified=True,
                phone_verified=False,
                last_login_at=datetime.now(timezone.utc)
            )
            db.add(user)

        user.last_login_at = datetime.now(timezone.utc)
        await db.commit()
        await db.refresh(user)

        access_token = create_access_token({
            "sub": str(user.id),
            "role": user.role.value
        })
        refresh_token = create_refresh_token({
            "sub": str(user.id)
        })

        return _google_popup_response(
            {
                "type": "CALLMATE_GOOGLE_LOGIN",
                "access_token": access_token,
                "refresh_token": refresh_token,
                "user": serialize_user(user)
            },
            title="CallMate AI Login",
            status_message="Completing Google login...",
            fallback_message="Please close this window and try Google login again.",
            target_origin=target_origin,
        )

    except HTTPException as exc:
        return _google_popup_response(
            {"type": "CALLMATE_GOOGLE_LOGIN", "error": exc.detail},
            title="CallMate AI Login",
            status_message="Google login error.",
            fallback_message="Please close this window and try Google login again.",
            target_origin=target_origin,
            status_code=exc.status_code,
        )
    except Exception:
        logger.exception("Google login failed")
        return _google_popup_response(
            {"type": "CALLMATE_GOOGLE_LOGIN", "error": "Google login failed. Please try again."},
            title="CallMate AI Login",
            status_message="Google login error.",
            fallback_message="Please close this window and try Google login again.",
            target_origin=target_origin,
            status_code=400,
        )

@router.post("/google/contacts/ticket")
async def create_google_contacts_ticket(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    raw_ticket = secrets.token_urlsafe(32)

    ticket_hash = hashlib.sha256(
        raw_ticket.encode("utf-8")
    ).hexdigest()

    ticket = GoogleOAuthTicket(
        user_id=current_user.id,
        ticket_hash=ticket_hash,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5)
    )

    db.add(ticket)
    await db.commit()

    return {
        "ticket": raw_ticket,
        "expires_in": 300
    }


@router.get("/google/contacts/start")
async def google_contacts_start(
    request: Request,
    ticket: str,
    db: AsyncSession = Depends(get_db)
):
    ticket_hash = hashlib.sha256(
        ticket.encode("utf-8")
    ).hexdigest()

    result = await db.execute(
        select(GoogleOAuthTicket).where(
            GoogleOAuthTicket.ticket_hash == ticket_hash,
            GoogleOAuthTicket.used_at.is_(None)
        )
    )

    stored_ticket = result.scalars().first()

    if not stored_ticket:
        raise HTTPException(
            status_code=400,
            detail="Invalid or already-used Google Contacts ticket."
        )

    now = datetime.now(timezone.utc)
    expiry = stored_ticket.expires_at

    if expiry.tzinfo is None:
        expiry = expiry.replace(tzinfo=timezone.utc)

    if expiry <= now:
        raise HTTPException(
            status_code=400,
            detail="Google Contacts ticket has expired."
        )

    request.session["google_contacts_user_id"] = stored_ticket.user_id
    request.session["google_contacts_frontend_origin"] = _allowed_frontend_origin(request)

    stored_ticket.used_at = now
    await db.commit()

    redirect_uri = str(
        request.url_for("google_contacts_callback")
    )

    return await oauth.google_contacts.authorize_redirect(
        request,
        redirect_uri
    )


@router.get("/google/contacts/callback", name="google_contacts_callback")
async def google_contacts_callback(
    request: Request,
    db: AsyncSession = Depends(get_db)
):
    target_origin = request.session.pop(
        "google_contacts_frontend_origin",
        settings.FRONTEND_URL.rstrip("/")
    )
    try:
        # Complete Google OAuth
        token = await oauth.google_contacts.authorize_access_token(request)

        access_token = token.get("access_token")

        if not access_token:
            raise HTTPException(
                status_code=400,
                detail="Google did not provide an access token."
            )

        # Get the user associated with this OAuth request
        user_id = request.session.pop(
            "google_contacts_user_id", None
        )

        if not user_id:
            raise HTTPException(
                status_code=400,
                detail="User session expired. Please try again."
            )

        result = await db.execute(
            select(User).where(User.id == user_id)
        )
        user = result.scalars().first()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="User account not found."
            )

        # Fetch Google Contacts
        google_contacts = []
        next_page_token = None

        async with httpx.AsyncClient(timeout=30.0) as client:
            while True:
                params = {
                    "personFields": (
                        "names,phoneNumbers,emailAddresses,"
                        "organizations,addresses"
                    ),
                    "pageSize": 1000
                }

                if next_page_token:
                    params["pageToken"] = next_page_token

                response = await client.get(
                    "https://people.googleapis.com/v1/people/me/connections",
                    headers={
                        "Authorization": f"Bearer {access_token}"
                    },
                    params=params
                )

                if response.status_code != 200:
                    logger.error(
                        "Google Contacts API error: %s",
                        response.text
                    )
                    raise HTTPException(
                        status_code=502,
                        detail="Unable to retrieve Google Contacts."
                    )

                data = response.json()
                google_contacts.extend(data.get("connections", []))

                next_page_token = data.get("nextPageToken")

                if not next_page_token:
                    break

        imported_count = 0
        skipped_count = 0
        imported_phones = set()

        for person in google_contacts:
            names = person.get("names", [])
            phones = person.get("phoneNumbers", [])
            emails = person.get("emailAddresses", [])
            organizations = person.get("organizations", [])
            addresses = person.get("addresses", [])

            if not names or not phones:
                skipped_count += 1
                continue

            primary_name = next(
                (
                    item for item in names
                    if item.get("metadata", {}).get("primary")
                ),
                names[0]
            )

            first_name = primary_name.get("givenName", "")
            last_name = primary_name.get("familyName", "")

            full_name = (
                primary_name.get("displayName")
                or f"{first_name} {last_name}".strip()
            )

            if not full_name:
                skipped_count += 1
                continue

            phone = next(
                (
                    item.get("value")
                    for item in phones
                    if item.get("value")
                ),
                None
            )

            if not phone:
                skipped_count += 1
                continue

            email = next(
                (
                    item.get("value")
                    for item in emails
                    if item.get("value")
                ),
                None
            )

            company = (
                organizations[0].get("name")
                if organizations else None
            )

            country = (
                addresses[0].get("country") or "India"
                if addresses else "India"
            )

            try:
                contact_data = ContactCreate(
                    first_name=first_name,
                    last_name=last_name,
                    name=full_name,
                    phone=phone,
                    email=email,
                    company=company,
                    organization=company,
                    country=country
                ).model_dump()

                normalized_phone = contact_data["phone"]

                if normalized_phone in imported_phones:
                    skipped_count += 1
                    continue

                existing = await db.execute(
                    select(Contact).where(
                        Contact.user_id == user_id,
                        Contact.phone == normalized_phone
                    )
                )

                if existing.scalars().first():
                    skipped_count += 1
                    continue

                new_contact = Contact(
                    user_id=user_id,
                    first_name=contact_data["first_name"],
                    last_name=contact_data["last_name"],
                    name=contact_data["name"],
                    phone=normalized_phone,
                    email=contact_data["email"],
                    company=contact_data["company"],
                    organization=contact_data["organization"],
                    country=contact_data["country"],
                    country_calling_code=contact_data["country_calling_code"],
                    relationship_type="personal",
                    preferred_language="en"
                )

                db.add(new_contact)
                imported_phones.add(normalized_phone)
                imported_count += 1

            except (ValueError, TypeError):
                skipped_count += 1
                continue

        await db.commit()

        return _google_popup_response(
            {
                "type": "CALLMATE_GOOGLE_CONTACTS_IMPORTED",
                "imported_count": imported_count,
                "skipped_count": skipped_count
            },
            title="CallMate AI - Contacts Imported",
            status_message="Google Contacts import completed.",
            fallback_message="Import completed. You can close this window.",
            target_origin=target_origin,
        )

    except HTTPException as exc:
        return _google_popup_response(
            {"type": "CALLMATE_GOOGLE_CONTACTS_IMPORTED", "error": exc.detail},
            title="CallMate AI - Contacts Import",
            status_message="Google Contacts import failed.",
            fallback_message="Import failed. Please close this window and try again.",
            target_origin=target_origin,
            status_code=exc.status_code,
        )

    except Exception:
        await db.rollback()
        logger.exception("Google Contacts import failed")
        return _google_popup_response(
            {"type": "CALLMATE_GOOGLE_CONTACTS_IMPORTED", "error": "Google Contacts import failed. Please try again."},
            title="CallMate AI - Contacts Import",
            status_message="Google Contacts import failed.",
            fallback_message="Import failed. Please close this window and try again.",
            target_origin=target_origin,
            status_code=400,
        )