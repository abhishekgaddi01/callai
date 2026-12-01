import logging
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from backend.app.models.role import Role, Permission, RolePermission
from backend.app.models.user import User, UserRole

logger = logging.getLogger(__name__)

DEFAULT_PERMISSIONS = [
    {"code": "dashboard.read", "module": "Dashboard", "name": "View Dashboard", "description": "Access administrative overview metrics and charts"},
    {"code": "users.read", "module": "Users", "name": "View Users", "description": "Inspect registered accounts and profile details"},
    {"code": "users.update", "module": "Users", "name": "Update Users", "description": "Update user preferences and verification states"},
    {"code": "users.suspend", "module": "Users", "name": "Suspend Users", "description": "Suspend or reactivate user accounts"},
    {"code": "roles.manage", "module": "Roles", "name": "Manage Roles", "description": "Assign roles and modify permission boundaries"},
    {"code": "settings.manage", "module": "Settings", "name": "System Settings", "description": "Modify operational system parameters and feature flags"},
    {"code": "reports.read", "module": "Reports", "name": "View Reports", "description": "Analyze call metrics, volume distribution, and export data"},
    {"code": "audit_logs.read", "module": "Audit Logs", "name": "View Audit Logs", "description": "Inspect security-sensitive administrative actions"},
]

DEFAULT_ROLES = [
    {
        "code": "SUPERADMIN",
        "name": "Super Admin",
        "description": "Full platform access across all administrative modules and security audits",
        "is_system_role": True,
        "permissions": ["dashboard.read", "users.read", "users.update", "users.suspend", "roles.manage", "settings.manage", "reports.read", "audit_logs.read"]
    },
    {
        "code": "ADMIN",
        "name": "Admin",
        "description": "Manage users, view reports, and configure application settings",
        "is_system_role": True,
        "permissions": ["dashboard.read", "users.read", "users.update", "users.suspend", "roles.manage", "settings.manage", "reports.read"]
    },
    {
        "code": "MANAGER",
        "name": "Manager",
        "description": "Manage teams, view users, and monitor operational call queues",
        "is_system_role": False,
        "permissions": ["dashboard.read", "users.read", "users.update", "roles.manage"]
    },
    {
        "code": "EDITOR",
        "name": "Editor",
        "description": "Edit call scripts, message templates, and view user directory",
        "is_system_role": False,
        "permissions": ["dashboard.read", "users.read"]
    },
    {
        "code": "VIEWER",
        "name": "Viewer",
        "description": "View-only access to dashboard statistics without modification rights",
        "is_system_role": False,
        "permissions": ["dashboard.read"]
    }
]

class RBACService:
    @staticmethod
    async def seed_defaults(db: AsyncSession) -> None:
        """Seeds default permissions and roles if not already present in the database."""
        # 1. Seed Permissions
        perm_map = {}
        for p_data in DEFAULT_PERMISSIONS:
            res = await db.execute(select(Permission).where(Permission.code == p_data["code"]))
            perm = res.scalars().first()
            if not perm:
                perm = Permission(
                    code=p_data["code"],
                    module=p_data["module"],
                    name=p_data["name"],
                    description=p_data["description"]
                )
                db.add(perm)
                await db.flush()
            perm_map[p_data["code"]] = perm.id

        # 2. Seed Roles and RolePermissions
        for r_data in DEFAULT_ROLES:
            res = await db.execute(select(Role).where(Role.code == r_data["code"]))
            role = res.scalars().first()
            if not role:
                role = Role(
                    code=r_data["code"],
                    name=r_data["name"],
                    description=r_data["description"],
                    is_system_role=r_data["is_system_role"]
                )
                db.add(role)
                await db.flush()

            # Ensure role permissions exist
            for p_code in r_data["permissions"]:
                p_id = perm_map.get(p_code)
                if p_id:
                    rp_res = await db.execute(
                        select(RolePermission).where(
                            RolePermission.role_id == role.id,
                            RolePermission.permission_id == p_id
                        )
                    )
                    if not rp_res.scalars().first():
                        db.add(RolePermission(role_id=role.id, permission_id=p_id))

        await db.commit()
        logger.info("RBAC roles and permissions verified.")

    @staticmethod
    async def get_roles_with_user_counts(db: AsyncSession):
        """Returns roles along with the real count of users assigned to each role."""
        roles_res = await db.execute(select(Role).order_by(Role.id.asc()))
        roles = roles_res.scalars().all()
        
        result = []
        for r in roles:
            # Map role code to UserRole enum if applicable
            user_count = 0
            if r.code == "SUPERADMIN":
                count_res = await db.execute(select(func.count(User.id)).where(User.role == UserRole.SUPERADMIN))
                user_count = count_res.scalar() or 0
            elif r.code == "ADMIN":
                count_res = await db.execute(select(func.count(User.id)).where(User.role == UserRole.ADMIN))
                user_count = count_res.scalar() or 0
            else:
                count_res = await db.execute(select(func.count(User.id)).where(User.role == UserRole.USER))
                user_count = count_res.scalar() or 0

            result.append({
                "id": r.id,
                "name": r.name,
                "code": r.code,
                "description": r.description,
                "is_system_role": r.is_system_role,
                "user_count": user_count
            })
        return result

    @staticmethod
    async def get_permissions_matrix(db: AsyncSession):
        """Builds the permissions matrix matching the reference architecture."""
        roles_res = await db.execute(select(Role).order_by(Role.id.asc()))
        roles = roles_res.scalars().all()

        perms_res = await db.execute(select(Permission).order_by(Permission.id.asc()))
        permissions = perms_res.scalars().all()

        # Get all role permissions
        rp_res = await db.execute(select(RolePermission))
        all_rp = rp_res.scalars().all()
        rp_set = {(rp.role_id, rp.permission_id) for rp in all_rp}

        modules = ["Dashboard", "Users", "Roles", "Settings", "Reports", "Audit Logs"]

        matrix = []
        for role in roles:
            role_row = {
                "role_id": role.id,
                "role_name": role.name,
                "role_code": role.code,
                "modules": {}
            }
            for mod in modules:
                # A module is allowed for this role if any permission in that module is granted
                mod_perms = [p for p in permissions if p.module.lower() == mod.lower()]
                is_allowed = any((role.id, p.id) in rp_set for p in mod_perms)
                role_row["modules"][mod] = is_allowed

            matrix.append(role_row)

        return {
            "modules": modules,
            "permissions": [{"id": p.id, "code": p.code, "module": p.module, "name": p.name} for p in permissions],
            "matrix": matrix
        }

    @staticmethod
    async def update_permissions_matrix(db: AsyncSession, matrix_updates: list) -> dict:
        """Allows Super Admin (1 Main Admin) to dynamically configure module permissions for roles."""
        perms_res = await db.execute(select(Permission))
        permissions = perms_res.scalars().all()

        for item in matrix_updates:
            role_code = item.get("role_code")
            if not role_code or role_code == "SUPERADMIN":
                # Super Admin always maintains full unconstrained access
                continue
            role_res = await db.execute(select(Role).where(Role.code == role_code))
            role = role_res.scalars().first()
            if not role:
                continue

            modules_map = item.get("modules", {})
            for mod_name, is_allowed in modules_map.items():
                mod_perms = [p for p in permissions if p.module.lower() == mod_name.lower()]
                for p in mod_perms:
                    rp_res = await db.execute(
                        select(RolePermission).where(
                            RolePermission.role_id == role.id,
                            RolePermission.permission_id == p.id
                        )
                    )
                    existing_rp = rp_res.scalars().first()
                    if is_allowed and not existing_rp:
                        db.add(RolePermission(role_id=role.id, permission_id=p.id))
                    elif not is_allowed and existing_rp:
                        await db.delete(existing_rp)

        await db.commit()
        return await RBACService.get_permissions_matrix(db)


