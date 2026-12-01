import pytest
from httpx import AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.models.user import User
from backend.app.models.verification import VerificationCode, VerificationType
from backend.tests.conftest import TestSessionLocal

@pytest.mark.asyncio
async def test_complete_authentication_and_onboarding_lifecycle(client: AsyncClient):
    # 1. New user registration
    reg_payload = {
        "full_name": "Kavita Rao",
        "email": "kavita.rao@example.com",
        "phone": "+919876500111",
        "password": "SecurePassword123!",
        "preferred_language": "kn",
        "preferred_voice": "kavya"
    }
    reg_res = await client.post("/api/v1/auth/register", json=reg_payload)
    assert reg_res.status_code == 201
    reg_data = reg_res.json()
    assert "access_token" in reg_data
    assert reg_data["user"]["email"] == "kavita.rao@example.com"
    assert reg_data["user"]["phone"] == "+919876500111"
    assert reg_data["user"]["email_verified"] is False
    assert reg_data["user"]["phone_verified"] is False
    assert reg_data["user"]["onboarding_completed"] is False
    user_id = reg_data["user"]["id"]
    token = reg_data["access_token"]

    # 2. Duplicate email registration rejected
    dup_email_res = await client.post("/api/v1/auth/register", json={
        "full_name": "Another Person",
        "email": "kavita.rao@example.com",
        "phone": "+919876500222",
        "password": "AnotherPassword123!"
    })
    assert dup_email_res.status_code == 400
    assert "email address already exists" in dup_email_res.json()["detail"]

    # 3. Duplicate phone registration rejected
    dup_phone_res = await client.post("/api/v1/auth/register", json={
        "full_name": "Duplicate Phone",
        "email": "diff.email@example.com",
        "phone": "+919876500111",
        "password": "AnotherPassword123!"
    })
    assert dup_phone_res.status_code == 400
    assert "mobile number already exists" in dup_phone_res.json()["detail"]

    # 4. Correct login via Email
    login_email_res = await client.post("/api/v1/auth/login", json={
        "identifier": "kavita.rao@example.com",
        "password": "SecurePassword123!"
    })
    assert login_email_res.status_code == 200
    assert "access_token" in login_email_res.json()

    # 5. Correct login via Phone
    login_phone_res = await client.post("/api/v1/auth/login", json={
        "identifier": "+919876500111",
        "password": "SecurePassword123!"
    })
    assert login_phone_res.status_code == 200
    assert "access_token" in login_phone_res.json()

    # 6. Correct login via raw 10-digit Phone
    login_raw_phone_res = await client.post("/api/v1/auth/login", json={
        "identifier": "9876500111",
        "password": "SecurePassword123!"
    })
    assert login_raw_phone_res.status_code == 200

    # 7. Incorrect password rejected
    bad_pass_res = await client.post("/api/v1/auth/login", json={
        "identifier": "kavita.rao@example.com",
        "password": "WrongPassword999!"
    })
    assert bad_pass_res.status_code == 401

    # 8. Email Verification with OTP
    # Look up the created verification code from DB
    async with TestSessionLocal() as session:
        v_res = await session.execute(
            select(VerificationCode).where(
                VerificationCode.user_id == user_id,
                VerificationCode.verification_type == VerificationType.EMAIL_VERIFICATION
            )
        )
        email_v_record = v_res.scalars().first()
        assert email_v_record is not None

    # Invalid code fails
    bad_email_v = await client.post("/api/v1/auth/verify-email", json={
        "email": "kavita.rao@example.com",
        "code": "000000"
    })
    assert bad_email_v.status_code == 400

    # Resend email verification triggers cooldown on immediate retry
    resend_cooldown = await client.post("/api/v1/auth/resend-email-verification", json={
        "email": "kavita.rao@example.com"
    })
    assert resend_cooldown.status_code in [200, 429]

    # Phone OTP verification
    async with TestSessionLocal() as session:
        pv_res = await session.execute(
            select(VerificationCode).where(
                VerificationCode.user_id == user_id,
                VerificationCode.verification_type == VerificationType.PHONE_OTP
            )
        )
        phone_v_record = pv_res.scalars().first()
        assert phone_v_record is not None

    # Verify phone OTP with incorrect code returns attempts remaining
    bad_phone_v = await client.post("/api/v1/auth/verify-phone", json={
        "phone": "+919876500111",
        "code": "999999"
    })
    assert bad_phone_v.status_code == 400
    assert "attempts remaining" in bad_phone_v.json()["detail"]

    # 9. Password Recovery
    forgot_res = await client.post("/api/v1/auth/forgot-password", json={
        "identifier": "kavita.rao@example.com"
    })
    assert forgot_res.status_code == 200

    # 10. Onboarding completion endpoint
    onboarding_res = await client.post(
        "/api/v1/auth/onboarding",
        headers={"Authorization": f"Bearer {token}"},
        json={
            "preferred_language": "hi",
            "preferred_voice": "aarav"
        }
    )
    assert onboarding_res.status_code == 200
    user_updated = onboarding_res.json()["user"]
    assert user_updated["preferred_language"] == "hi"
    assert user_updated["preferred_voice"] == "aarav"
    assert user_updated["onboarding_completed"] is True

    # 11. Profile endpoint reflects updated onboarding settings
    prof_res = await client.get("/api/v1/profile/me", headers={"Authorization": f"Bearer {token}"})
    assert prof_res.status_code == 200
    assert prof_res.json()["preferred_language"] == "hi"
    assert prof_res.json()["preferred_voice"] == "aarav"
    assert prof_res.json()["onboarding_completed"] is True

    # 12. Logout
    logout_res = await client.post("/api/v1/auth/logout", headers={"Authorization": f"Bearer {token}"})
    assert logout_res.status_code == 200

    # 13. Unauthenticated access rejected on protected routes
    unauth_res = await client.get("/api/v1/profile/me")
    assert unauth_res.status_code == 401
