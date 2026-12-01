import pytest
from httpx import AsyncClient
from sqlalchemy.ext.asyncio import AsyncSession
from backend.app.core.security import get_password_hash
from backend.app.models.user import User, UserRole, UserStatus
from backend.app.models.call import CallLog, CallStatus

@pytest.mark.asyncio
async def test_admin_api_comprehensive(client: AsyncClient, db_session: AsyncSession):
    # Setup Super Admin
    superadmin = User(
        email="superadmin_ops@callmate.ai",
        hashed_password=get_password_hash("SuperSecurePassword123!"),
        full_name="Super Admin Ops",
        role=UserRole.SUPERADMIN,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    # Setup Regular Admin
    admin_user = User(
        email="regular_admin@callmate.ai",
        hashed_password=get_password_hash("AdminPassword123!"),
        full_name="Regular Admin",
        role=UserRole.ADMIN,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    # Setup Standard User
    regular_user = User(
        email="john_doe@example.com",
        hashed_password=get_password_hash("UserPassword123!"),
        full_name="John Doe",
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    db_session.add(superadmin)
    db_session.add(admin_user)
    db_session.add(regular_user)
    await db_session.commit()
    await db_session.refresh(superadmin)
    await db_session.refresh(admin_user)
    await db_session.refresh(regular_user)

    # Add sample call logs
    call1 = CallLog(
        user_id=regular_user.id,
        recipient_phone="+19876543210",
        status=CallStatus.COMPLETED,
        duration_seconds=65.0,
        transcript="Test conversation transcript",
        summary="Customer agreed to schedule appointment"
    )
    call2 = CallLog(
        user_id=regular_user.id,
        recipient_phone="+19876543211",
        status=CallStatus.FAILED,
        duration_seconds=5.0,
        failure_reason="Line Busy"
    )
    db_session.add(call1)
    db_session.add(call2)
    await db_session.commit()

    # Login as Super Admin
    login_res = await client.post("/api/v1/auth/login", json={
        "email": "superadmin_ops@callmate.ai",
        "password": "SuperSecurePassword123!"
    })
    token = login_res.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # 1. Test Admin Metrics
    metrics_res = await client.get("/api/v1/admin/metrics", headers=headers)
    assert metrics_res.status_code == 200
    metrics = metrics_res.json()
    assert metrics["total_users"] >= 3
    assert metrics["total_calls"] >= 2
    assert metrics["total_transcriptions"] >= 1
    assert metrics["total_summaries"] >= 1
    assert len(metrics["call_volume_trend"]) == 7
    assert len(metrics["user_signups_trend"]) == 7

    # 2. Test Admin Calls with status filter
    calls_res = await client.get("/api/v1/admin/calls", headers=headers)
    assert calls_res.status_code == 200
    assert len(calls_res.json()) >= 2

    comp_calls = await client.get("/api/v1/admin/calls?status_filter=COMPLETED", headers=headers)
    assert comp_calls.status_code == 200
    assert all(c["status"] == "COMPLETED" for c in comp_calls.json())

    # 3. Test Users List with search and filter
    users_res = await client.get("/api/v1/admin/users?search=john", headers=headers)
    assert users_res.status_code == 200
    assert any(u["email"] == "john_doe@example.com" for u in users_res.json())

    # 4. Test Self-suspension guard
    self_suspend = await client.put(
        f"/api/v1/admin/users/{superadmin.id}/status",
        headers=headers,
        json={"status": "SUSPENDED", "reason": "Self test"}
    )
    assert self_suspend.status_code == 400

    # 5. Test Self-demotion guard
    self_demote = await client.put(
        f"/api/v1/admin/users/{superadmin.id}/role",
        headers=headers,
        json={"role": "USER"}
    )
    assert self_demote.status_code == 400

    # 6. Test Settings Update and Listing
    set_res = await client.put(
        "/api/v1/admin/settings/system_banner_msg",
        headers=headers,
        json={"value": "Welcome to CallMate AI Governance", "description": "Global banner"}
    )
    assert set_res.status_code == 200
    assert set_res.json()["key"] == "system_banner_msg"

    list_settings = await client.get("/api/v1/admin/settings", headers=headers)
    assert list_settings.status_code == 200
    assert any(s["key"] == "system_banner_msg" for s in list_settings.json())

    # 7. Test Audit Logs
    audit_res = await client.get("/api/v1/admin/audit-logs", headers=headers)
    assert audit_res.status_code == 200
    assert len(audit_res.json()) >= 1

    # 8. Test Admin Roles Endpoint (Image 2)
    roles_res = await client.get("/api/v1/admin/roles", headers=headers)
    assert roles_res.status_code == 200
    roles_data = roles_res.json()
    assert len(roles_data) >= 5
    role_codes = [r["code"] for r in roles_data]
    assert "SUPERADMIN" in role_codes
    assert "ADMIN" in role_codes
    assert "VIEWER" in role_codes

    # 9. Test Permissions Matrix Endpoint (Image 2)
    matrix_res = await client.get("/api/v1/admin/permissions-matrix", headers=headers)
    assert matrix_res.status_code == 200
    matrix_data = matrix_res.json()
    assert "modules" in matrix_data
    assert "matrix" in matrix_data
    assert len(matrix_data["modules"]) >= 6
    superadmin_row = next((r for r in matrix_data["matrix"] if r["role_code"] == "SUPERADMIN"), None)
    assert superadmin_row is not None
    assert superadmin_row["modules"]["Dashboard"] is True

    # 10. Test Service Health Endpoint
    health_res = await client.get("/api/v1/admin/health", headers=headers)
    assert health_res.status_code == 200
    health_data = health_res.json()
    assert health_data["overall_status"] == "HEALTHY"
    assert len(health_data["services"]) >= 4
    service_names = [s["name"] for s in health_data["services"]]
    assert any("Database" in name for name in service_names)
    assert any("Backend" in name for name in service_names)


@pytest.mark.asyncio
async def test_subadmin_management_and_access_control(client: AsyncClient, db_session: AsyncSession):
    """
    Test suite verifying the 1 Main Admin (Primary Super Admin) model:
    - Master Admin can list, create, edit, and revoke Sub-Admins.
    - Delegated Sub-Admins have specific allowed_modules.
    - Non-superadmins and sub-admins cannot create or manage sub-admins.
    - Master Super Admin cannot be demoted, deleted, or constrained.
    - Master Admin can update the dynamic Permissions Matrix.
    """
    # 1. Setup Master Super Admin & Regular User
    master_admin = User(
        email="master_superadmin@callmate.ai",
        hashed_password=get_password_hash("MasterAdminPass123!"),
        full_name="Master Super Admin",
        role=UserRole.SUPERADMIN,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    test_user = User(
        email="general_employee@example.com",
        hashed_password=get_password_hash("UserPass123!"),
        full_name="General Employee",
        role=UserRole.USER,
        status=UserStatus.ACTIVE,
        is_verified=True
    )
    db_session.add(master_admin)
    db_session.add(test_user)
    await db_session.commit()
    await db_session.refresh(master_admin)
    await db_session.refresh(test_user)

    # Login as Master Super Admin
    login_res = await client.post("/api/v1/auth/login", json={
        "email": "master_superadmin@callmate.ai",
        "password": "MasterAdminPass123!"
    })
    assert login_res.status_code == 200
    master_token = login_res.json()["access_token"]
    master_headers = {"Authorization": f"Bearer {master_token}"}

    # 2. List Sub-Admins
    list_res = await client.get("/api/v1/admin/subadmins", headers=master_headers)
    assert list_res.status_code == 200
    subadmins = list_res.json()
    assert any(sa["email"] == "master_superadmin@callmate.ai" for sa in subadmins)

    # 3. Create a new Sub-Admin by 1 Main Admin
    create_res = await client.post(
        "/api/v1/admin/subadmins",
        headers=master_headers,
        json={
            "full_name": "Call Ops Delegate",
            "email": "callops_subadmin@callmate.ai",
            "password": "SubAdminPassword123!",
            "custom_role": "Call Operations Lead",
            "allowed_modules": ["Dashboard", "Calls"]
        }
    )
    assert create_res.status_code == 201
    created_subadmin = create_res.json()
    subadmin_id = created_subadmin["id"]
    assert created_subadmin["email"] == "callops_subadmin@callmate.ai"
    assert created_subadmin["custom_role"] == "Call Operations Lead"
    assert created_subadmin["allowed_modules"] == ["Dashboard", "Calls"]

    # 4. Attempt to create subadmin as regular user -> 403 Forbidden
    user_login = await client.post("/api/v1/auth/login", json={
        "email": "general_employee@example.com",
        "password": "UserPass123!"
    })
    user_headers = {"Authorization": f"Bearer {user_login.json()['access_token']}"}
    forbidden_res = await client.post(
        "/api/v1/admin/subadmins",
        headers=user_headers,
        json={
            "full_name": "Hacker Subadmin",
            "email": "hacker@example.com",
            "password": "Password123!",
            "custom_role": "Sub-Admin",
            "allowed_modules": ["Dashboard"]
        }
    )
    assert forbidden_res.status_code == 403

    # 5. Login as the newly created Sub-Admin
    subadmin_login = await client.post("/api/v1/auth/login", json={
        "email": "callops_subadmin@callmate.ai",
        "password": "SubAdminPassword123!"
    })
    assert subadmin_login.status_code == 200
    subadmin_token = subadmin_login.json()["access_token"]
    subadmin_headers = {"Authorization": f"Bearer {subadmin_token}"}

    # Verify that Sub-Admin cannot create other Sub-Admins (only 1 Main Admin can)
    subadmin_mgmt_res = await client.post(
        "/api/v1/admin/subadmins",
        headers=subadmin_headers,
        json={
            "full_name": "Another SubAdmin",
            "email": "another@callmate.ai",
            "password": "Password123!",
            "custom_role": "Sub-Admin",
            "allowed_modules": ["Dashboard"]
        }
    )
    assert subadmin_mgmt_res.status_code == 403

    # 6. Master Super Admin updates Sub-Admin access and permissions
    update_res = await client.put(
        f"/api/v1/admin/subadmins/{subadmin_id}/access",
        headers=master_headers,
        json={
            "custom_role": "Senior Communications Officer",
            "allowed_modules": ["Dashboard", "Calls", "Users", "Reports"]
        }
    )
    assert update_res.status_code == 200
    updated_info = update_res.json()
    assert updated_info["custom_role"] == "Senior Communications Officer"
    assert "Reports" in updated_info["allowed_modules"]

    # 7. Guard: Cannot restrict or demote the 1 Main Admin
    guard_res = await client.put(
        f"/api/v1/admin/subadmins/{master_admin.id}/access",
        headers=master_headers,
        json={
            "allowed_modules": ["Dashboard"]
        }
    )
    assert guard_res.status_code == 400
    assert "primary Super Administrator account retains full" in guard_res.json()["detail"]

    # 8. Dynamic Permissions Matrix update
    matrix_res = await client.get("/api/v1/admin/permissions-matrix", headers=master_headers)
    assert matrix_res.status_code == 200
    current_matrix = matrix_res.json()

    matrix_update_res = await client.put(
        "/api/v1/admin/permissions-matrix",
        headers=master_headers,
        json={"matrix": current_matrix["matrix"]}
    )
    assert matrix_update_res.status_code == 200
    assert "matrix" in matrix_update_res.json()
    assert "modules" in matrix_update_res.json()

    # 9. Master Admin revokes Sub-Admin privileges
    revoke_res = await client.delete(
        f"/api/v1/admin/subadmins/{subadmin_id}",
        headers=master_headers
    )
    assert revoke_res.status_code == 200
    assert "access revoked" in revoke_res.json()["message"]

    # 10. Guard: Cannot delete the primary Super Admin
    del_guard_res = await client.delete(
        f"/api/v1/admin/subadmins/{master_admin.id}",
        headers=master_headers
    )
    assert del_guard_res.status_code == 400
    assert "Cannot delete or demote the primary Super Administrator" in del_guard_res.json()["detail"]

    # 11. Admin User Management CRUD (Add User, Phone Search, Update, Delete)
    create_user_res = await client.post(
        "/api/v1/admin/users",
        headers=master_headers,
        json={
            "full_name": "Kavya Nair",
            "email": "kavya.nair@example.com",
            "phone": "+919876540001",
            "password": "UserPass123!",
            "role": "USER",
            "status": "ACTIVE"
        }
    )
    assert create_user_res.status_code == 201
    created_uid = create_user_res.json()["id"]

    phone_search_res = await client.get("/api/v1/admin/users?search=9876540001", headers=master_headers)
    assert phone_search_res.status_code == 200
    assert any(u["id"] == created_uid for u in phone_search_res.json())

    update_user_res = await client.put(
        f"/api/v1/admin/users/{created_uid}",
        headers=master_headers,
        json={"full_name": "Kavya N.", "status": "SUSPENDED"}
    )
    assert update_user_res.status_code == 200
    assert update_user_res.json()["status"] == "SUSPENDED"

    del_user_res = await client.delete(f"/api/v1/admin/users/{created_uid}", headers=master_headers)
    assert del_user_res.status_code == 200


