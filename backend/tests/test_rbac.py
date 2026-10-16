import pytest
from httpx import AsyncClient
from backend.app.core.security import get_password_hash
from backend.app.models.user import User, UserRole, UserStatus
from sqlalchemy.ext.asyncio import AsyncSession

@pytest.mark.asyncio
async def test_rbac_and_admin_security(client: AsyncClient, db_session: AsyncSession):
    # 1. Create a Super Admin directly in DB
    superadmin = User(
        email="superadmin.test@callmate.ai",
        hashed_password=get_password_hash("SuperSecureAdmin123!"),
        full_name="Super Admin Tester",
        role=UserRole.SUPERADMIN,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    # Create standard user
    regular_user = User(
        email="regular.user@example.com",
        hashed_password=get_password_hash("RegularUser123!"),
        full_name="Regular User",
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    db_session.add(superadmin)
    db_session.add(regular_user)
    await db_session.commit()
    await db_session.refresh(superadmin)
    await db_session.refresh(regular_user)

    # 2. Login as regular user
    user_login = await client.post("/api/v1/auth/login", json={
        "email": "regular.user@example.com",
        "password": "RegularUser123!"
    })
    user_token = user_login.json()["access_token"]

    # Regular user attempting admin endpoint MUST get 403 Forbidden
    forbidden_res = await client.get("/api/v1/admin/metrics", headers={"Authorization": f"Bearer {user_token}"})
    assert forbidden_res.status_code == 403

    # 3. Login as Super Admin
    admin_login = await client.post("/api/v1/auth/login", json={
        "email": "superadmin.test@callmate.ai",
        "password": "SuperSecureAdmin123!"
    })
    admin_token = admin_login.json()["access_token"]

    # Super Admin accessing admin metrics
    admin_metrics = await client.get("/api/v1/admin/metrics", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_metrics.status_code == 200
    assert "total_users" in admin_metrics.json()

    # Super Admin promotes regular user to Admin
    role_change = await client.put(
        f"/api/v1/admin/users/{regular_user.id}/role",
        headers={"Authorization": f"Bearer {admin_token}"},
        json={"role": "ADMIN"}
    )
    assert role_change.status_code == 200
    assert role_change.json()["role"] == "ADMIN"
