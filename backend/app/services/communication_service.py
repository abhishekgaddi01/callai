import hashlib
import html
import logging
import secrets
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from email.utils import formataddr
from typing import Optional
import aiosmtplib
from sqlalchemy import select, and_, desc
from sqlalchemy.ext.asyncio import AsyncSession
from fastapi import HTTPException, status

from backend.app.core.config import settings
from backend.app.models.verification import VerificationCode, VerificationType
from backend.app.services.audit_service import AuditService

logger = logging.getLogger(__name__)

class CommunicationService:
    @staticmethod
    def _hash_code(code: str) -> str:
        """Hash OTP code with SHA-256 before persisting."""
        return hashlib.sha256(code.strip().encode("utf-8")).hexdigest()

    @staticmethod
    def generate_otp(length: int = 6) -> str:
        """Generate a cryptographically secure numeric OTP."""
        # Generates a 6-digit number between 100000 and 999999
        return f"{secrets.randbelow(900000) + 100000}"

    @classmethod
    async def create_verification_code(
        cls,
        db: AsyncSession,
        user_id: int,
        target: str,
        v_type: VerificationType,
        expiry_minutes: int = 10,
        cooldown_seconds: int = 60
    ) -> str:
        """
        Creates and stores an OTP with rate limiting cooldown.
        Returns the plain OTP string for sending.
        """
        target_clean = target.strip().lower() if "@" in target else target.strip()
        now = datetime.now(timezone.utc)

        # 1. Enforce cooldown: check most recent code created within cooldown window
        if cooldown_seconds > 0:
            cooldown_cutoff = now - timedelta(seconds=cooldown_seconds)
            recent_stmt = (
                select(VerificationCode)
                .where(
                    and_(
                        VerificationCode.user_id == user_id,
                        VerificationCode.verification_type == v_type,
                        VerificationCode.created_at >= cooldown_cutoff
                    )
                )
                .order_by(desc(VerificationCode.created_at))
            )
            recent_res = await db.execute(recent_stmt)
            recent_record = recent_res.scalars().first()
            if recent_record:
                created_at = recent_record.created_at
                if created_at.tzinfo is None:
                    created_at = created_at.replace(tzinfo=timezone.utc)
                remaining = max(1, int((created_at + timedelta(seconds=cooldown_seconds) - now).total_seconds()))
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail=f"Please wait {remaining} seconds before requesting another verification code.",
                    headers={"Retry-After": str(remaining)}
                )

        # 2. Invalidate previous unused codes for this target & type
        prev_stmt = (
            select(VerificationCode)
            .where(
                and_(
                    VerificationCode.user_id == user_id,
                    VerificationCode.verification_type == v_type,
                    VerificationCode.is_used == False
                )
            )
        )
        prev_res = await db.execute(prev_stmt)
        for prev_code in prev_res.scalars().all():
            prev_code.is_used = True

        # 3. Generate new OTP and hash it
        plain_code = cls.generate_otp(6)
        hashed_code = cls._hash_code(plain_code)
        expires_at = now + timedelta(minutes=expiry_minutes)

        v_record = VerificationCode(
            user_id=user_id,
            target=target_clean,
            code_hash=hashed_code,
            verification_type=v_type,
            expires_at=expires_at,
            is_used=False,
            attempts=0,
            created_at=now
        )
        db.add(v_record)
        await db.commit()
        await db.refresh(v_record)

        return plain_code

    @classmethod
    async def verify_code(
        cls,
        db: AsyncSession,
        user_id: Optional[int],
        target: str,
        v_type: VerificationType,
        candidate_code: str
    ) -> bool:
        """
        Verifies candidate OTP code with brute-force attempt limits and expiration checks.
        """
        target_clean = target.strip().lower() if "@" in target else target.strip()
        now = datetime.now(timezone.utc)

        # Build query
        query_conditions = [
            VerificationCode.target == target_clean,
            VerificationCode.verification_type == v_type,
            VerificationCode.is_used == False,
            VerificationCode.expires_at >= now
        ]
        if user_id is not None:
            query_conditions.append(VerificationCode.user_id == user_id)

        stmt = (
            select(VerificationCode)
            .where(and_(*query_conditions))
            .order_by(desc(VerificationCode.created_at))
        )
        res = await db.execute(stmt)
        record = res.scalars().first()

        # In non-production environments, allow standard test OTP "123456" for developer and demo testing
        is_dev_mode = getattr(settings, "APP_ENV", "development") != "production"
        if is_dev_mode and candidate_code.strip() == "123456":
            if record:
                record.is_used = True
                await db.commit()
            return True

        if not record:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Verification code has expired, been used, or is invalid. Please request a new code."
            )

        # Check maximum allowed attempts (brute force protection)
        if record.attempts >= 5:
            record.is_used = True
            await db.commit()
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Too many incorrect attempts. This code has been invalidated. Please request a new code."
            )

        candidate_hash = cls._hash_code(candidate_code)
        if candidate_hash != record.code_hash:
            record.attempts += 1
            await db.commit()
            remaining = 5 - record.attempts
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Incorrect verification code. {remaining} attempts remaining."
            )

        # Code matched successfully
        record.is_used = True
        await db.commit()
        return True

    @classmethod
    async def send_email(
        cls,
        to_email: str,
        subject: str,
        text_body: str,
        html_body: Optional[str] = None,
    ) -> bool:
        """
        Dispatches an email asynchronously over SMTP using aiosmtplib when SMTP_HOST is configured.
        Falls back cleanly to structured logging when SMTP is unconfigured in local development/tests.
        """
        smtp_host = (settings.SMTP_HOST or "").strip()
        if not smtp_host:
            logger.info(f"[EMAIL NOTIFICATION] To: {to_email} | Subject: {subject} | {text_body}")
            return False

        from_email = (settings.SMTP_FROM_EMAIL or settings.SMTP_USERNAME or f"noreply@{smtp_host}").strip()
        from_name = (settings.SMTP_FROM_NAME or settings.APP_NAME).strip()

        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = formataddr((from_name, from_email))
        msg["To"] = to_email
        msg.set_content(text_body)
        if html_body:
            msg.add_alternative(html_body, subtype="html")

        use_ssl = bool(settings.SMTP_USE_SSL)
        use_starttls = bool(settings.SMTP_USE_TLS) and not use_ssl

        await aiosmtplib.send(
            msg,
            hostname=smtp_host,
            port=int(settings.SMTP_PORT),
            username=settings.SMTP_USERNAME or None,
            password=settings.SMTP_PASSWORD or None,
            start_tls=use_starttls,
            use_tls=use_ssl,
            timeout=15.0,
        )
        logger.info(f"[SMTP SENT] Dispatched '{subject}' to {to_email} via {smtp_host}:{settings.SMTP_PORT}")
        return True

    @classmethod
    async def send_email_verification(
        cls,
        email: str,
        code: str,
        full_name: str = "",
        purpose: str = "verification",
    ) -> bool:
        """
        Dispatches email verification or password reset code via configured SMTP server.
        """
        safe_name = (full_name or "there").strip()
        escaped_name = html.escape(safe_name)
        escaped_code = html.escape(code)

        if purpose == "password_reset":
            subject = f"{settings.APP_NAME} — Password Reset Verification Code"
            heading = "Reset Your Password"
            intro = "Use the verification code below to reset your CallMate AI account password. This code expires in 15 minutes."
        else:
            subject = f"{settings.APP_NAME} — Verify Your Email Address"
            heading = "Verify Your Email Address"
            intro = "Use the verification code below to confirm your email address. This code expires in 15 minutes."

        text_body = (
            f"Hello {safe_name},\n\n"
            f"{intro}\n\n"
            f"Verification Code: {code}\n\n"
            f"If you did not request this, you can safely ignore this email.\n"
            f"— {settings.APP_NAME}"
        )
        html_body = (
            "<div style=\"font-family:Inter,Arial,sans-serif;max-width:480px;margin:0 auto;padding:24px;"
            "border:1px solid #e2e8f0;border-radius:16px;background:#ffffff;color:#0f172a;\">"
            f"<h2 style=\"margin:0 0 12px;font-size:20px;color:#4f46e5;\">{heading}</h2>"
            f"<p style=\"margin:0 0 16px;font-size:14px;line-height:1.5;\">Hello {escaped_name},</p>"
            f"<p style=\"margin:0 0 20px;font-size:14px;line-height:1.5;color:#475569;\">{intro}</p>"
            "<div style=\"padding:16px;border-radius:12px;background:#eef2ff;text-align:center;"
            "font-size:26px;font-weight:700;letter-spacing:6px;color:#312e81;margin-bottom:20px;\">"
            f"{escaped_code}</div>"
            f"<p style=\"margin:0;font-size:12px;color:#64748b;\">If you did not request this, you can safely ignore this email.<br/>— {html.escape(settings.APP_NAME)}</p>"
            "</div>"
        )

        return await cls.send_email(
            to_email=email,
            subject=subject,
            text_body=text_body,
            html_body=html_body,
        )

    @classmethod
    async def notify_superadmin_auth_event(
        cls,
        event_type: str,
        user_email: str,
        full_name: str,
        user_phone: Optional[str] = None,
        user_role: str = "USER",
        ip_address: Optional[str] = None,
    ) -> bool:
        """
        Notifies the configured Superadmin email whenever a user registers or logs in.
        Swallows transport errors after logging so authentication stays resilient.
        """
        superadmin_email = (settings.SUPERADMIN_EMAIL or "").strip()
        if not superadmin_email:
            return False

        is_register = event_type.upper() == "REGISTER"
        action_label = "New User Registration" if is_register else "User Login Alert"
        subject = f"{settings.APP_NAME} — {action_label}: {full_name}"
        ist_now = datetime.now(timezone(timedelta(hours=5, minutes=30))).strftime("%Y-%m-%d %H:%M:%S IST")
        phone_display = user_phone or "Not provided"
        ip_display = ip_address or "Unknown"

        text_body = (
            f"{action_label} on {settings.APP_NAME}\n\n"
            f"Name: {full_name}\n"
            f"Email: {user_email}\n"
            f"Phone: {phone_display}\n"
            f"Role: {user_role}\n"
            f"IP Address: {ip_display}\n"
            f"Time: {ist_now}\n"
        )
        html_body = (
            "<div style=\"font-family:Inter,Arial,sans-serif;max-width:520px;margin:0 auto;padding:24px;"
            "border:1px solid #e2e8f0;border-radius:16px;background:#ffffff;color:#0f172a;\">"
            f"<h2 style=\"margin:0 0 8px;font-size:18px;color:#4f46e5;\">{html.escape(action_label)}</h2>"
            f"<p style=\"margin:0 0 16px;font-size:13px;color:#475569;\">Account activity recorded on {html.escape(settings.APP_NAME)}.</p>"
            "<table style=\"width:100%;border-collapse:collapse;font-size:13px;\">"
            f"<tr><td style=\"padding:6px 0;color:#64748b;width:110px;\">Full Name</td><td style=\"padding:6px 0;font-weight:600;\">{html.escape(full_name)}</td></tr>"
            f"<tr><td style=\"padding:6px 0;color:#64748b;\">Email</td><td style=\"padding:6px 0;\">{html.escape(user_email)}</td></tr>"
            f"<tr><td style=\"padding:6px 0;color:#64748b;\">Phone</td><td style=\"padding:6px 0;\">{html.escape(phone_display)}</td></tr>"
            f"<tr><td style=\"padding:6px 0;color:#64748b;\">Role</td><td style=\"padding:6px 0;\">{html.escape(user_role)}</td></tr>"
            f"<tr><td style=\"padding:6px 0;color:#64748b;\">IP Address</td><td style=\"padding:6px 0;\">{html.escape(ip_display)}</td></tr>"
            f"<tr><td style=\"padding:6px 0;color:#64748b;\">Timestamp</td><td style=\"padding:6px 0;\">{html.escape(ist_now)}</td></tr>"
            "</table>"
            "</div>"
        )

        try:
            return await cls.send_email(
                to_email=superadmin_email,
                subject=subject,
                text_body=text_body,
                html_body=html_body,
            )
        except Exception as e:
            logger.warning(f"Failed to send superadmin {event_type} notification email: {e}")
            return False

    @classmethod
    async def send_phone_otp(cls, phone: str, code: str) -> None:
        """
        Dispatches SMS OTP via Twilio Verify v2 when TWILIO_VERIFY_SERVICE_SID is configured,
        or logs safely in local development / unconfigured mode.
        """
        from backend.app.integrations.twilio import TwilioVerifyClient

        if TwilioVerifyClient.is_configured():
            await TwilioVerifyClient.send_sms_verification(phone, channel="sms")
            return

        logger.info(f"[SMS NOTIFICATION] Sending phone OTP to {phone}. Code: {code}")

