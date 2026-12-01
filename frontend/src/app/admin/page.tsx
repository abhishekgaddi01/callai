"use client";

import React, { useState, useEffect, useCallback } from "react";
import {
  Shield,
  Users,
  PhoneCall,
  Activity,
  Search,
  CheckCircle2,
  AlertTriangle,
  FileText,
  Sliders,
  Settings,
  RefreshCw,
  UserCheck,
  Phone,
  BarChart2,
  Lock,
  Download,
  Check,
  Minus,
  LayoutDashboard,
  ChevronLeft,
  ChevronRight,
  Plus,
  Eye,
  Edit3,
  X,
  LogIn,
  UserPlus,
  Key,
  ShieldAlert,
  ShieldCheck,
  Save,
  Trash2,
  Calendar
} from "lucide-react";
import {
  ResponsiveContainer,
  LineChart,
  Line,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend
} from "recharts";
import { useAuth } from "@/lib/auth-context";
import { api } from "@/lib/api";
import CallDetailModal from "@/components/CallDetailModal";

const ALL_SYSTEM_MODULES = [
  { id: "Dashboard", name: "Dashboard", desc: "Overview metrics, telemetry charts & stats" },
  { id: "Calls", name: "Calls & Logs", desc: "Global call records, audio playback & transcripts" },
  { id: "Users", name: "Users Management", desc: "User accounts directory & status management" },
  { id: "Settings", name: "System Settings", desc: "Telephony, scheduler frequency & safety limits" },
  { id: "Reports", name: "Reports & Analytics", desc: "Call trends, growth metrics & data exports" },
  { id: "Audit Logs", name: "Audit Logs", desc: "Security-sensitive operational logs" },
  { id: "Roles", name: "Roles & Access Control", desc: "Sub-Admins and RBAC permissions matrix" }
];

type AdminTab = "overview" | "users" | "subadmins" | "roles" | "calls" | "audit" | "settings" | "health";

export default function AdminPage() {
  const { user, isAdmin, isSuperAdmin, login, isLoading: authLoading } = useAuth();

  const [activeTab, setActiveTab] = useState<AdminTab>("overview");
  const [isMounted, setIsMounted] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Real Admin Login Form State (when unauthenticated or non-admin)
  const [loginEmail, setLoginEmail] = useState("abhishekpatrot30@gmail.com");
  const [loginPassword, setLoginPassword] = useState("");
  const [isLoggingIn, setIsLoggingIn] = useState(false);
  const [loginError, setLoginError] = useState<string | null>(null);

  // Real Backend Telemetry & Collections (Zero fake defaults)
  const [metrics, setMetrics] = useState<any>({
    total_users: 0,
    active_users: 0,
    total_schedules: 0,
    total_calls_completed: 0,
    total_calls_failed: 0,
    total_calls: 0,
    success_rate_percent: 0,
    total_roles: 0,
    total_permissions: 0,
    total_audit_events: 0,
    roles_summary: [],
    call_volume_trend: [],
    recent_users: [],
    recent_activity: []
  });

  const [permissionsMatrix, setPermissionsMatrix] = useState<any>({
    modules: [],
    roles: [],
    matrix: {}
  });

  const [subAdmins, setSubAdmins] = useState<any[]>([]);
  const [usersList, setUsersList] = useState<any[]>([]);
  const [allCalls, setAllCalls] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [serviceHealth, setServiceHealth] = useState<any>(null);

  // Filters & Pagination
  const [searchUser, setSearchUser] = useState("");
  const [userRoleFilter, setUserRoleFilter] = useState("ALL");
  const [userStatusFilter, setUserStatusFilter] = useState("ALL");
  const [usersPage, setUsersPage] = useState(1);
  const usersPageSize = 6;

  const [searchAudit, setSearchAudit] = useState("");
  const [auditActionFilter, setAuditActionFilter] = useState("ALL");
  const [searchCall, setSearchCall] = useState("");
  const [selectedCallId, setSelectedCallId] = useState<number | null>(null);

  // Controlled System Settings state
  const [pollInterval, setPollInterval] = useState("15");
  const [maxCallDuration, setMaxCallDuration] = useState("600");
  const [isSavingSettings, setIsSavingSettings] = useState(false);

  // User Management Modals (+ Add User / Edit User)
  const [showAddUserModal, setShowAddUserModal] = useState(false);
  const [newUserForm, setNewUserForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    password: "",
    role: "USER",
    status: "ACTIVE"
  });
  const [editingUser, setEditingUser] = useState<any | null>(null);

  // Sub-Admin Modals
  const [showNewSubAdminModal, setShowNewSubAdminModal] = useState(false);
  const [showEditSubAdminModal, setShowEditSubAdminModal] = useState(false);
  const [selectedSubAdminForEdit, setSelectedSubAdminForEdit] = useState<any | null>(null);
  const [newSubAdminForm, setNewSubAdminForm] = useState({
    full_name: "",
    email: "",
    password: "",
    custom_role: "Operations Sub-Admin",
    allowed_modules: ["Dashboard", "Calls", "Users"]
  });

  const loadAdminData = useCallback(async () => {
    if (!user || (!isAdmin && !isSuperAdmin)) return;
    setIsLoading(true);
    try {
      const [m, matrixData, u, c, a, s, h, subs] = await Promise.all([
        api.getAdminMetrics().catch(() => null),
        api.getAdminPermissionsMatrix().catch(() => null),
        api.listUsers().catch(() => []),
        api.listAllCalls("ALL", 100).catch(() => []),
        api.listAuditLogs(100).catch(() => []),
        api.listSettings().catch(() => []),
        api.getServiceHealth().catch(() => null),
        api.listSubAdmins().catch(() => [])
      ]);

      if (m) setMetrics(m);

      if (matrixData) {
        const normalizedModules = Array.isArray(matrixData.modules)
          ? matrixData.modules.map((item: any) =>
              typeof item === "string" ? { name: item, icon: item } : item
            )
          : [];
        const normalizedMatrix: Record<string, Record<string, boolean>> = {};
        const normalizedRolesList: any[] = [];
        if (Array.isArray(matrixData.matrix)) {
          matrixData.matrix.forEach((row: any) => {
            if (row.role_code) {
              normalizedMatrix[row.role_code] = row.modules || {};
              normalizedRolesList.push({
                code: row.role_code,
                name: row.role_name || row.role_code,
                description: row.description || "",
                user_count: row.user_count ?? 0
              });
            }
          });
        }
        setPermissionsMatrix({
          modules: normalizedModules,
          roles: normalizedRolesList,
          matrix: normalizedMatrix
        });
      }

      if (Array.isArray(subs)) setSubAdmins(subs);
      if (Array.isArray(u)) setUsersList(u);
      if (Array.isArray(c)) setAllCalls(c);
      if (Array.isArray(a)) setAuditLogs(a);
      if (Array.isArray(s)) {
        const poll = s.find((item: any) => item.key === "scheduler_poll_seconds");
        const maxDur = s.find((item: any) => item.key === "max_call_duration_seconds");
        if (poll?.value) setPollInterval(poll.value);
        if (maxDur?.value) setMaxCallDuration(maxDur.value);
      }
      if (h) setServiceHealth(h);
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e?.message || "Failed to load admin telemetry." });
    } finally {
      setIsLoading(false);
    }
  }, [user, isAdmin, isSuperAdmin]);

  useEffect(() => {
    setIsMounted(true);
  }, []);

  useEffect(() => {
    if (isMounted && user && (isAdmin || isSuperAdmin)) {
      loadAdminData();
    }
  }, [isMounted, user, isAdmin, isSuperAdmin, loadAdminData]);

  const handleAdminLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setLoginError(null);
    setIsLoggingIn(true);
    try {
      const res = await api.login({
        identifier: loginEmail.trim(),
        password: loginPassword
      });
      if (res.user.role !== "ADMIN" && res.user.role !== "SUPERADMIN") {
        setLoginError("This account does not have Administrator or Super Administrator privileges.");
        setIsLoggingIn(false);
        return;
      }
      login(res.access_token, res.user);
      setStatusMessage({ type: "success", text: `Signed in as ${res.user.full_name} (${res.user.role}).` });
    } catch (err: any) {
      setLoginError(err?.message || "Invalid administrator credentials.");
    } finally {
      setIsLoggingIn(false);
    }
  };

  // User Management CRUD Handlers (Screen 10)
  const handleCreateUser = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsLoading(true);
    setStatusMessage(null);
    try {
      await api.createAdminUser({
        full_name: newUserForm.full_name.trim(),
        email: newUserForm.email.trim(),
        phone: newUserForm.phone.trim() || undefined,
        password: newUserForm.password,
        role: newUserForm.role,
        status: newUserForm.status
      });
      setStatusMessage({ type: "success", text: `User '${newUserForm.email}' created successfully!` });
      setShowAddUserModal(false);
      setNewUserForm({ full_name: "", email: "", phone: "", password: "", role: "USER", status: "ACTIVE" });
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to create user." });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveEditUser = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editingUser) return;
    setIsLoading(true);
    setStatusMessage(null);
    try {
      await api.updateAdminUser(editingUser.id, {
        full_name: editingUser.full_name,
        phone: editingUser.phone,
        status: editingUser.status,
        role: isSuperAdmin ? editingUser.role : undefined
      });
      setStatusMessage({ type: "success", text: `Updated account '${editingUser.email}'.` });
      setEditingUser(null);
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to update user." });
    } finally {
      setIsLoading(false);
    }
  };

  const handleDeleteUser = async (targetUser: any) => {
    if (!isSuperAdmin) {
      setStatusMessage({ type: "error", text: "Only Super Administrator can delete user accounts." });
      return;
    }
    if (!confirm(`Permanently delete user ${targetUser.email}?`)) return;
    try {
      await api.deleteAdminUser(targetUser.id);
      setStatusMessage({ type: "success", text: `User ${targetUser.email} deleted.` });
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to delete user." });
    }
  };

  const handleToggleUserStatus = async (targetUser: any) => {
    const newStatus = targetUser.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    if (!confirm(`Change ${targetUser.email} status to ${newStatus}?`)) return;
    try {
      await api.updateUserStatus(targetUser.id, newStatus, "Administrative status review");
      setStatusMessage({ type: "success", text: `User ${targetUser.email} is now ${newStatus}` });
      await loadAdminData();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e?.message || "Failed to update user status" });
    }
  };

  const handleRoleChange = async (userId: number, newRole: string) => {
    if (!isSuperAdmin) return;
    if (!confirm(`Change user role to ${newRole}?`)) return;
    try {
      await api.updateUserRole(userId, newRole);
      setStatusMessage({ type: "success", text: `User role updated to ${newRole}` });
      await loadAdminData();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e?.message || "Role change failed" });
    }
  };

  // Sub-Admin Handlers
  const handleCreateSubAdmin = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isSuperAdmin) return;
    try {
      setIsLoading(true);
      await api.createSubAdmin(newSubAdminForm);
      setStatusMessage({ type: "success", text: `Sub-Admin '${newSubAdminForm.email}' created.` });
      setShowNewSubAdminModal(false);
      setNewSubAdminForm({
        full_name: "",
        email: "",
        password: "",
        custom_role: "Operations Sub-Admin",
        allowed_modules: ["Dashboard", "Calls", "Users"]
      });
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to create sub-admin" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleSaveSubAdminAccess = async () => {
    if (!selectedSubAdminForEdit || !isSuperAdmin) return;
    try {
      setIsLoading(true);
      await api.updateSubAdminAccess(selectedSubAdminForEdit.id, {
        full_name: selectedSubAdminForEdit.full_name,
        custom_role: selectedSubAdminForEdit.custom_role,
        allowed_modules: selectedSubAdminForEdit.allowed_modules,
        status: selectedSubAdminForEdit.status
      });
      setStatusMessage({ type: "success", text: `Permissions updated for ${selectedSubAdminForEdit.email}` });
      setShowEditSubAdminModal(false);
      setSelectedSubAdminForEdit(null);
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to update sub-admin access" });
    } finally {
      setIsLoading(false);
    }
  };

  const handleRevokeSubAdmin = async (id: number, email: string) => {
    if (!isSuperAdmin) return;
    if (!confirm(`Revoke administrative access for ${email}?`)) return;
    try {
      setIsLoading(true);
      await api.deleteSubAdmin(id);
      setStatusMessage({ type: "success", text: `Administrative privileges revoked for ${email}` });
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to revoke sub-admin" });
    } finally {
      setIsLoading(false);
    }
  };

  // Matrix Handlers
  const handleToggleMatrixCell = (roleCode: string, moduleName: string) => {
    if (!isSuperAdmin || roleCode === "SUPERADMIN") return;
    setPermissionsMatrix((prev: any) => {
      const currentRoleMatrix = prev.matrix?.[roleCode] || {};
      return {
        ...prev,
        matrix: {
          ...prev.matrix,
          [roleCode]: {
            ...currentRoleMatrix,
            [moduleName]: !Boolean(currentRoleMatrix[moduleName])
          }
        }
      };
    });
  };

  const handleSaveMatrixChanges = async () => {
    if (!isSuperAdmin) return;
    try {
      setIsLoading(true);
      const matrixPayload = (permissionsMatrix.roles || []).map((r: any) => ({
        role_code: r.code,
        role_name: r.name,
        modules: permissionsMatrix.matrix?.[r.code] || {}
      }));
      await api.updatePermissionsMatrix(matrixPayload);
      setStatusMessage({ type: "success", text: "Role permission matrix saved!" });
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to update permissions matrix" });
    } finally {
      setIsLoading(false);
    }
  };

  // Controlled System Settings Save Handler
  const handleSaveSystemSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!isSuperAdmin) {
      setStatusMessage({ type: "error", text: "Only Super Administrator can modify system settings." });
      return;
    }
    setIsSavingSettings(true);
    setStatusMessage(null);
    try {
      await Promise.all([
        api.updateSetting("scheduler_poll_seconds", pollInterval, "Background scheduler polling interval in seconds"),
        api.updateSetting("max_call_duration_seconds", maxCallDuration, "Maximum outbound call duration limit in seconds")
      ]);
      setStatusMessage({ type: "success", text: "System settings saved successfully." });
      await loadAdminData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to save system settings." });
    } finally {
      setIsSavingSettings(false);
    }
  };

  const exportAuditLogJson = () => {
    const dataStr = "data:text/json;charset=utf-8," + encodeURIComponent(JSON.stringify(auditLogs, null, 2));
    const downloadAnchor = document.createElement("a");
    downloadAnchor.setAttribute("href", dataStr);
    downloadAnchor.setAttribute("download", `callmate_audit_log_${new Date().toISOString().slice(0, 10)}.json`);
    document.body.appendChild(downloadAnchor);
    downloadAnchor.click();
    downloadAnchor.remove();
  };

  if (!isMounted || authLoading) {
    return (
      <div className="py-24 text-center space-y-3">
        <div className="w-10 h-10 border-4 border-indigo-600 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-semibold">Loading Admin Console...</p>
      </div>
    );
  }

  // Require real Admin authentication (Zero fake telemetry when unauthenticated)
  if (!user || !isAdmin) {
    return (
      <div className="min-h-[75vh] flex items-center justify-center py-8 px-4">
        <div className="max-w-md w-full bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl p-7 shadow-xl space-y-5">
          <div className="text-center space-y-2">
            <div className="w-12 h-12 rounded-2xl bg-[#0F172A] text-white flex items-center justify-center mx-auto shadow-md">
              <ShieldCheck className="w-6 h-6 text-indigo-400" />
            </div>
            <h1 className="text-xl font-extrabold text-slate-900 dark:text-white">
              Admin Dashboard Login
            </h1>
            <p className="text-xs text-slate-500 dark:text-slate-400">
              {user
                ? `Signed in as ${user.email} (${user.role}). Administrator credentials are required.`
                : "Sign in with your Administrator or Super Administrator credentials."}
            </p>
          </div>

          {loginError && (
            <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{loginError}</span>
            </div>
          )}

          <form onSubmit={handleAdminLogin} className="space-y-4 text-xs">
            <div>
              <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1">
                Admin Email
              </label>
              <input
                type="email"
                required
                value={loginEmail}
                onChange={(e) => setLoginEmail(e.target.value)}
                placeholder="abhishekpatrot30@gmail.com"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div>
              <label className="block font-bold text-slate-700 dark:text-slate-300 mb-1">
                Password
              </label>
              <input
                type="password"
                required
                value={loginPassword}
                onChange={(e) => setLoginPassword(e.target.value)}
                placeholder="••••••••"
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 text-slate-900 dark:text-white outline-none focus:ring-2 focus:ring-indigo-500"
              />
            </div>

            <div className="flex items-center justify-between">
              <button
                type="button"
                onClick={() => {
                  setLoginEmail("abhishekpatrot30@gmail.com");
                  setLoginPassword("Abhi@1234");
                }}
                className="text-[11px] font-semibold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1"
              >
                <Key className="w-3 h-3" />
                <span>Fill Main Admin Demo Credentials</span>
              </button>
            </div>

            <button
              type="submit"
              disabled={isLoggingIn}
              className="w-full py-3 rounded-xl font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-sm transition-all flex items-center justify-center gap-2 disabled:opacity-50"
            >
              <LogIn className="w-4 h-4" />
              <span>{isLoggingIn ? "Signing In..." : "Sign In to Admin Dashboard"}</span>
            </button>
          </form>
        </div>
      </div>
    );
  }

  // Filtered Lists & Pagination
  const filteredUsers = usersList.filter((u) => {
    const q = searchUser.toLowerCase();
    const matchesSearch =
      !q ||
      u.email?.toLowerCase().includes(q) ||
      u.full_name?.toLowerCase().includes(q) ||
      u.phone?.toLowerCase().includes(q);
    const matchesRole = userRoleFilter === "ALL" || u.role?.toUpperCase() === userRoleFilter.toUpperCase();
    const matchesStatus = userStatusFilter === "ALL" || u.status?.toUpperCase() === userStatusFilter.toUpperCase();
    return matchesSearch && matchesRole && matchesStatus;
  });

  const totalUserPages = Math.max(1, Math.ceil(filteredUsers.length / usersPageSize));
  const safeUsersPage = Math.min(usersPage, totalUserPages);
  const paginatedUsers = filteredUsers.slice((safeUsersPage - 1) * usersPageSize, safeUsersPage * usersPageSize);

  const filteredAudits = auditLogs.filter((a) => {
    const q = searchAudit.toLowerCase();
    const matchesSearch =
      !q ||
      a.actor_email?.toLowerCase().includes(q) ||
      a.details?.toLowerCase().includes(q) ||
      a.action?.toLowerCase().includes(q);
    const matchesAction = auditActionFilter === "ALL" || a.action === auditActionFilter;
    return matchesSearch && matchesAction;
  });

  const filteredCalls = allCalls.filter(
    (c) =>
      !searchCall ||
      c.recipient_phone?.includes(searchCall) ||
      c.contact?.name?.toLowerCase().includes(searchCall.toLowerCase()) ||
      c.telephony_provider?.toLowerCase().includes(searchCall.toLowerCase())
  );

  const sidebarItems: Array<{ id: AdminTab; label: string; icon: any }> = [
    { id: "overview", label: "Dashboard", icon: LayoutDashboard },
    { id: "users", label: "User Management", icon: Users },
    { id: "subadmins", label: "Sub-Admins", icon: ShieldAlert },
    { id: "roles", label: "Roles & Permissions", icon: Shield },
    { id: "calls", label: "Calls & Logs", icon: Phone },
    { id: "audit", label: "Audit Logs", icon: FileText },
    { id: "settings", label: "System Settings", icon: Settings },
    { id: "health", label: "Service Health", icon: Activity }
  ];

  const tabTitles: Record<AdminTab, string> = {
    overview: "Dashboard",
    users: "Admin User Management",
    subadmins: "Sub-Admins & Access Control",
    roles: "Roles & Permissions Matrix",
    calls: "Calls & Logs",
    audit: "Security Audit Logs",
    settings: "System Settings",
    health: "Service Health"
  };

  const todayFormatted = new Date().toLocaleDateString("en-US", {
    month: "short",
    day: "2-digit",
    year: "numeric"
  });

  return (
    <div className="max-w-7xl mx-auto pb-10">
      <div className="flex flex-col lg:flex-row rounded-3xl overflow-hidden border border-slate-200 dark:border-slate-800 shadow-lg bg-white dark:bg-slate-900 min-h-[750px]">
        {/* DARK NAVY LEFT SIDEBAR (Matching Screens 9 & 10) */}
        <aside className="w-full lg:w-64 bg-[#0F172A] text-slate-200 flex flex-col justify-between shrink-0">
          <div>
            {/* Brand Header */}
            <div className="p-5 flex items-center gap-3 border-b border-slate-800/80">
              <div className="w-9 h-9 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-sm">
                <PhoneCall className="w-5 h-5" />
              </div>
              <div>
                <p className="text-sm font-extrabold text-white tracking-tight">CallMate AI</p>
                <p className="text-[10px] text-indigo-300 font-semibold">Admin Console</p>
              </div>
            </div>

            {/* Navigation Items */}
            <nav className="p-3 space-y-1 flex lg:block overflow-x-auto gap-1">
              {sidebarItems.map((item) => {
                const Icon = item.icon;
                const active = activeTab === item.id;
                return (
                  <button
                    key={item.id}
                    type="button"
                    onClick={() => setActiveTab(item.id)}
                    className={`w-full flex items-center gap-3 px-3.5 py-2.5 rounded-xl text-xs font-semibold transition-all whitespace-nowrap ${
                      active
                        ? "bg-indigo-600 text-white shadow-sm"
                        : "text-slate-300 hover:bg-slate-800/80 hover:text-white"
                    }`}
                  >
                    <Icon className="w-4 h-4 shrink-0" />
                    <span>{item.label}</span>
                  </button>
                );
              })}
            </nav>
          </div>

          {/* Bottom Admin Profile Card (Matching Screens 9 & 10) */}
          <div className="hidden lg:flex items-center gap-3 p-4 m-3 rounded-2xl bg-slate-800/70 border border-slate-700/60">
            <div className="w-9 h-9 rounded-full bg-indigo-500 text-white font-bold text-xs flex items-center justify-center shrink-0">
              {user.full_name ? user.full_name.slice(0, 2).toUpperCase() : "AD"}
            </div>
            <div className="min-w-0">
              <p className="text-xs font-bold text-white truncate">{user.full_name}</p>
              <p className="text-[10px] text-slate-400 truncate">{user.email}</p>
            </div>
          </div>
        </aside>

        {/* MAIN WHITE/LIGHT PANEL */}
        <div className="flex-1 min-w-0 bg-slate-50/70 dark:bg-slate-950/60 flex flex-col">
          {/* Top Header Bar */}
          <header className="bg-white dark:bg-slate-900 px-6 py-4 border-b border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-4">
            <div>
              <h1 className="text-xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                {tabTitles[activeTab]}
              </h1>
              <p className="text-[11px] text-slate-500 flex items-center gap-1.5 mt-0.5">
                <Calendar className="w-3 h-3" />
                <span>{todayFormatted}</span>
                <span>•</span>
                <span>{isSuperAdmin ? "Primary Super Admin" : (user.custom_role || "Sub-Admin")}</span>
              </p>
            </div>

            <div className="flex items-center gap-3">
              <button
                type="button"
                onClick={loadAdminData}
                className="p-2 rounded-xl border border-slate-200 dark:border-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                title="Refresh telemetry"
              >
                <RefreshCw className={`w-4 h-4 ${isLoading ? "animate-spin text-indigo-600" : ""}`} />
              </button>
              <div className="flex items-center gap-2 px-3 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700 text-xs font-bold text-slate-800 dark:text-white">
                <div className="w-6 h-6 rounded-full bg-indigo-600 text-white text-[10px] flex items-center justify-center">
                  {user.full_name?.charAt(0) || "A"}
                </div>
                <span>{user.role === "SUPERADMIN" ? "Admin" : "Sub-Admin"}</span>
              </div>
            </div>
          </header>

          {/* Status Message Toast */}
          <div className="p-5 sm:p-6 space-y-6 flex-1">
            {statusMessage && (
              <div
                className={`p-3.5 rounded-xl text-xs flex items-center justify-between gap-2.5 ${
                  statusMessage.type === "success"
                    ? "bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300"
                    : "bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300"
                }`}
              >
                <div className="flex items-center gap-2">
                  {statusMessage.type === "success" ? <CheckCircle2 className="w-4 h-4 shrink-0" /> : <AlertTriangle className="w-4 h-4 shrink-0" />}
                  <span>{statusMessage.text}</span>
                </div>
                <button type="button" onClick={() => setStatusMessage(null)}>
                  <X className="w-4 h-4" />
                </button>
              </div>
            )}

            {/* ==============================================================
                TAB 1: ADMIN DASHBOARD OVERVIEW (Screen 9)
                ============================================================== */}
            {activeTab === "overview" && (
              <div className="space-y-6">
                {/* 4 KPI Cards (Real Database Stats) */}
                <div className="grid grid-cols-1 sm:grid-cols-2 xl:grid-cols-4 gap-4">
                  <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-500">Total Users</span>
                      <div className="w-9 h-9 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 flex items-center justify-center">
                        <Users className="w-4 h-4" />
                      </div>
                    </div>
                    <p className="text-2xl font-extrabold text-slate-900 dark:text-white">
                      {(metrics.total_users ?? 0).toLocaleString()}
                    </p>
                    <p className="text-[11px] font-semibold text-emerald-600">
                      {metrics.active_users ?? 0} active accounts
                    </p>
                  </div>

                  <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-500">Total Calls</span>
                      <div className="w-9 h-9 rounded-xl bg-blue-50 dark:bg-blue-950/60 text-blue-600 flex items-center justify-center">
                        <PhoneCall className="w-4 h-4" />
                      </div>
                    </div>
                    <p className="text-2xl font-extrabold text-slate-900 dark:text-white">
                      {(metrics.total_calls ?? 0).toLocaleString()}
                    </p>
                    <p className="text-[11px] font-semibold text-blue-600">
                      {metrics.total_schedules ?? 0} scheduled total
                    </p>
                  </div>

                  <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-500">Success Rate</span>
                      <div className="w-9 h-9 rounded-xl bg-emerald-50 dark:bg-emerald-950/60 text-emerald-600 flex items-center justify-center">
                        <CheckCircle2 className="w-4 h-4" />
                      </div>
                    </div>
                    <p className="text-2xl font-extrabold text-slate-900 dark:text-white">
                      {metrics.success_rate_percent ?? 0}%
                    </p>
                    <p className="text-[11px] font-semibold text-emerald-600">
                      {metrics.total_calls_completed ?? 0} completed • {metrics.total_calls_failed ?? 0} failed
                    </p>
                  </div>

                  <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-2">
                    <div className="flex items-center justify-between">
                      <span className="text-xs font-semibold text-slate-500">Active Users</span>
                      <div className="w-9 h-9 rounded-xl bg-purple-50 dark:bg-purple-950/60 text-purple-600 flex items-center justify-center">
                        <UserCheck className="w-4 h-4" />
                      </div>
                    </div>
                    <p className="text-2xl font-extrabold text-slate-900 dark:text-white">
                      {(metrics.active_users ?? 0).toLocaleString()}
                    </p>
                    <p className="text-[11px] font-semibold text-purple-600">
                      {metrics.total_audit_events ?? 0} audit events logged
                    </p>
                  </div>
                </div>

                {/* Lower 2-Column Layout: Recent Users + Call Statistics Chart & Recent Activity */}
                <div className="grid grid-cols-1 xl:grid-cols-12 gap-6">
                  {/* Left: Recent Users Table (7 cols) */}
                  <div className="xl:col-span-7 bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs flex flex-col justify-between">
                    <div>
                      <div className="flex items-center justify-between mb-4">
                        <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">Recent Users</h2>
                        <button
                          type="button"
                          onClick={() => setActiveTab("users")}
                          className="text-xs font-bold text-indigo-600 hover:underline"
                        >
                          Manage all users →
                        </button>
                      </div>

                      <div className="overflow-x-auto">
                        <table className="w-full text-left text-xs">
                          <thead className="border-b border-slate-100 dark:border-slate-800 text-slate-400 text-[11px] uppercase">
                            <tr>
                              <th className="pb-2.5 font-bold">Name</th>
                              <th className="pb-2.5 font-bold">Email</th>
                              <th className="pb-2.5 font-bold">Role</th>
                              <th className="pb-2.5 font-bold">Status</th>
                              <th className="pb-2.5 font-bold text-right">Joined</th>
                            </tr>
                          </thead>
                          <tbody className="divide-y divide-slate-100 dark:divide-slate-800/70">
                            {(metrics.recent_users?.length ? metrics.recent_users : usersList.slice(0, 6)).map((u: any) => (
                              <tr key={u.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/30">
                                <td className="py-3 pr-3">
                                  <div className="flex items-center gap-2.5">
                                    <div className="w-7 h-7 rounded-full bg-indigo-100 dark:bg-indigo-950 text-indigo-700 dark:text-indigo-300 font-bold text-[11px] flex items-center justify-center shrink-0">
                                      {u.full_name?.charAt(0) || "U"}
                                    </div>
                                    <span className="font-bold text-slate-900 dark:text-white truncate max-w-[120px]">
                                      {u.full_name}
                                    </span>
                                  </div>
                                </td>
                                <td className="py-3 pr-3 text-slate-500 truncate max-w-[150px]">{u.email}</td>
                                <td className="py-3 pr-3 text-slate-600 dark:text-slate-300 font-medium">{u.role}</td>
                                <td className="py-3 pr-3">
                                  <span
                                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                                      u.status === "ACTIVE"
                                        ? "bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                                        : "bg-rose-50 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                                    }`}
                                  >
                                    {u.status}
                                  </span>
                                </td>
                                <td className="py-3 text-right text-slate-400 whitespace-nowrap">
                                  {u.created_at ? new Date(u.created_at).toLocaleDateString() : "-"}
                                </td>
                              </tr>
                            ))}
                            {!usersList.length && !metrics.recent_users?.length && (
                              <tr>
                                <td colSpan={5} className="py-8 text-center text-slate-400">
                                  No users recorded yet.
                                </td>
                              </tr>
                            )}
                          </tbody>
                        </table>
                      </div>
                    </div>
                  </div>

                  {/* Right: Call Statistics Multi-line Chart + Recent Activity (5 cols) */}
                  <div className="xl:col-span-5 space-y-5">
                    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-3">
                      <div className="flex items-center justify-between">
                        <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">Call Statistics</h2>
                        <span className="text-[11px] font-semibold text-slate-400">Last 7 days</span>
                      </div>

                      <div className="h-52 w-full">
                        <ResponsiveContainer width="100%" height="100%">
                          <LineChart data={metrics.call_volume_trend || []}>
                            <CartesianGrid strokeDasharray="3 3" stroke="#e2e8f0" />
                            <XAxis dataKey="date" tick={{ fontSize: 10 }} />
                            <YAxis allowDecimals={false} tick={{ fontSize: 10 }} width={28} />
                            <Tooltip contentStyle={{ fontSize: "11px", borderRadius: "10px" }} />
                            <Legend wrapperStyle={{ fontSize: "11px" }} />
                            <Line type="monotone" dataKey="completed" name="Completed" stroke="#10b981" strokeWidth={2} dot={{ r: 3 }} />
                            <Line type="monotone" dataKey="failed" name="Failed" stroke="#ef4444" strokeWidth={2} dot={{ r: 3 }} />
                            <Line type="monotone" dataKey="scheduled" name="Scheduled" stroke="#3b82f6" strokeWidth={2} dot={{ r: 3 }} />
                          </LineChart>
                        </ResponsiveContainer>
                      </div>
                    </div>

                    <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-2xl p-5 shadow-xs space-y-3">
                      <div className="flex items-center justify-between">
                        <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">Recent Activity</h2>
                        <button
                          type="button"
                          onClick={() => setActiveTab("audit")}
                          className="text-[11px] font-bold text-indigo-600 hover:underline"
                        >
                          View logs →
                        </button>
                      </div>
                      <div className="space-y-2.5">
                        {(metrics.recent_activity?.length ? metrics.recent_activity : auditLogs.slice(0, 4)).slice(0, 4).map((act: any) => (
                          <div key={act.id} className="flex items-start justify-between gap-2 text-xs">
                            <div className="min-w-0">
                              <p className="font-semibold text-slate-800 dark:text-slate-200 truncate">
                                {act.action}: <span className="font-normal text-slate-500">{act.details || act.actor_email}</span>
                              </p>
                            </div>
                            <span className="text-[10px] text-slate-400 shrink-0">
                              {act.created_at ? new Date(act.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" }) : ""}
                            </span>
                          </div>
                        ))}
                        {!auditLogs.length && !metrics.recent_activity?.length && (
                          <p className="text-xs text-slate-400 py-2">No recent security/platform events.</p>
                        )}
                      </div>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* ==============================================================
                TAB 2: ADMIN USER MANAGEMENT (Screen 10)
                ============================================================== */}
            {activeTab === "users" && (
              <div className="space-y-4">
                <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-col md:flex-row items-center justify-between gap-3 shadow-xs">
                  <div className="relative w-full md:flex-1 max-w-md">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={searchUser}
                      onChange={(e) => {
                        setSearchUser(e.target.value);
                        setUsersPage(1);
                      }}
                      placeholder="Search users by name, email or phone..."
                      className="w-full pl-9 pr-4 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800/60 text-xs outline-none focus:ring-2 focus:ring-indigo-500"
                    />
                  </div>

                  <div className="flex flex-wrap items-center gap-2.5 w-full md:w-auto justify-end">
                    <select
                      value={userRoleFilter}
                      onChange={(e) => {
                        setUserRoleFilter(e.target.value);
                        setUsersPage(1);
                      }}
                      className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-bold outline-none"
                    >
                      <option value="ALL">All Roles</option>
                      <option value="SUPERADMIN">Super Admin</option>
                      <option value="ADMIN">Admin</option>
                      <option value="USER">User</option>
                    </select>

                    <select
                      value={userStatusFilter}
                      onChange={(e) => {
                        setUserStatusFilter(e.target.value);
                        setUsersPage(1);
                      }}
                      className="px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-bold outline-none"
                    >
                      <option value="ALL">All Status</option>
                      <option value="ACTIVE">Active</option>
                      <option value="SUSPENDED">Suspended</option>
                    </select>

                    <button
                      type="button"
                      onClick={() => setShowAddUserModal(true)}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-xs transition-all"
                    >
                      <Plus className="w-3.5 h-3.5" />
                      <span>Add User</span>
                    </button>
                  </div>
                </div>

                {/* Users Table */}
                <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-800 text-slate-500 font-bold uppercase tracking-wider text-[10px]">
                        <tr>
                          <th className="py-3.5 px-6">Name</th>
                          <th className="py-3.5 px-4">Email</th>
                          <th className="py-3.5 px-4">Role</th>
                          <th className="py-3.5 px-4">Status</th>
                          <th className="py-3.5 px-6 text-right">Actions</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {paginatedUsers.length === 0 ? (
                          <tr>
                            <td colSpan={5} className="py-12 text-center text-slate-500">
                              No users match your search or filter.
                            </td>
                          </tr>
                        ) : (
                          paginatedUsers.map((u) => {
                            const isSelf = u.id === user?.id;
                            return (
                              <tr key={u.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40 transition-colors">
                                <td className="py-3.5 px-6">
                                  <div className="flex items-center gap-3">
                                    <div className="w-8 h-8 rounded-full bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 font-bold text-xs flex items-center justify-center shrink-0">
                                      {u.full_name?.slice(0, 2).toUpperCase() || "U"}
                                    </div>
                                    <div>
                                      <p className="font-bold text-slate-900 dark:text-white">
                                        {u.full_name || "CallMate User"} {isSelf && "(You)"}
                                      </p>
                                      {u.phone && <p className="text-[11px] text-slate-400 font-mono">{u.phone}</p>}
                                    </div>
                                  </div>
                                </td>
                                <td className="py-3.5 px-4 font-mono text-slate-600 dark:text-slate-300">{u.email}</td>
                                <td className="py-3.5 px-4 whitespace-nowrap">
                                  {isSuperAdmin && !isSelf ? (
                                    <select
                                      value={u.role}
                                      onChange={(e) => handleRoleChange(u.id, e.target.value)}
                                      className="px-2.5 py-1 rounded-lg border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-bold outline-none"
                                    >
                                      <option value="SUPERADMIN">Super Admin</option>
                                      <option value="ADMIN">Admin</option>
                                      <option value="USER">User</option>
                                    </select>
                                  ) : (
                                    <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                                      {u.role}
                                    </span>
                                  )}
                                </td>
                                <td className="py-3.5 px-4 whitespace-nowrap">
                                  <span
                                    className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full ${
                                      u.status === "ACTIVE"
                                        ? "bg-emerald-50 text-emerald-700 border border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300"
                                        : "bg-rose-50 text-rose-700 border border-rose-200 dark:bg-rose-950/60 dark:text-rose-300"
                                    }`}
                                  >
                                    {u.status}
                                  </span>
                                </td>
                                <td className="py-3.5 px-6 text-right whitespace-nowrap">
                                  {!isSelf && (
                                    <div className="inline-flex items-center gap-1.5">
                                      <button
                                        type="button"
                                        onClick={() => setEditingUser({ ...u })}
                                        className="p-1.5 rounded-lg text-slate-500 hover:text-indigo-600 hover:bg-indigo-50 dark:hover:bg-indigo-950/40"
                                        title="Edit user"
                                      >
                                        <Edit3 className="w-3.5 h-3.5" />
                                      </button>
                                      <button
                                        type="button"
                                        onClick={() => handleToggleUserStatus(u)}
                                        className={`px-2.5 py-1 rounded-lg text-[11px] font-semibold border transition-colors ${
                                          u.status === "ACTIVE"
                                            ? "text-rose-600 hover:bg-rose-50 border-rose-200"
                                            : "text-emerald-600 hover:bg-emerald-50 border-emerald-200"
                                        }`}
                                      >
                                        {u.status === "ACTIVE" ? "Suspend" : "Activate"}
                                      </button>
                                      {isSuperAdmin && u.role !== "SUPERADMIN" && (
                                        <button
                                          type="button"
                                          onClick={() => handleDeleteUser(u)}
                                          className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                                          title="Delete user"
                                        >
                                          <Trash2 className="w-3.5 h-3.5" />
                                        </button>
                                      )}
                                    </div>
                                  )}
                                </td>
                              </tr>
                            );
                          })
                        )}
                      </tbody>
                    </table>
                  </div>

                  {/* Pagination Footer matching Screen 10 */}
                  <div className="px-6 py-3.5 border-t border-slate-100 dark:border-slate-800 flex items-center justify-between text-xs text-slate-500">
                    <span>
                      Showing {filteredUsers.length === 0 ? 0 : (safeUsersPage - 1) * usersPageSize + 1}–
                      {Math.min(safeUsersPage * usersPageSize, filteredUsers.length)} of {filteredUsers.length} users
                    </span>
                    <div className="flex items-center gap-1.5">
                      <button
                        type="button"
                        disabled={safeUsersPage <= 1}
                        onClick={() => setUsersPage((p) => Math.max(1, p - 1))}
                        className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-800 disabled:opacity-40 hover:bg-slate-100"
                      >
                        <ChevronLeft className="w-3.5 h-3.5" />
                      </button>
                      <span className="px-2 font-bold text-slate-800 dark:text-white">
                        {safeUsersPage} / {totalUserPages}
                      </span>
                      <button
                        type="button"
                        disabled={safeUsersPage >= totalUserPages}
                        onClick={() => setUsersPage((p) => Math.min(totalUserPages, p + 1))}
                        className="p-1.5 rounded-lg border border-slate-200 dark:border-slate-800 disabled:opacity-40 hover:bg-slate-100"
                      >
                        <ChevronRight className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {/* ==============================================================
                TAB 3: SUB-ADMINS & ACCESS CONTROL
                ============================================================== */}
            {activeTab === "subadmins" && (
              <div className="space-y-4">
                <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
                  <div className="p-5 border-b border-slate-100 dark:border-slate-800 flex items-center justify-between">
                    <div>
                      <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">
                        Active Sub-Admins & Module Access ({subAdmins.length})
                      </h2>
                      <p className="text-xs text-slate-500">
                        Primary Super Admin grants and revokes delegated administrative access.
                      </p>
                    </div>
                    {isSuperAdmin && (
                      <button
                        type="button"
                        onClick={() => setShowNewSubAdminModal(true)}
                        className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700"
                      >
                        <UserPlus className="w-3.5 h-3.5" />
                        <span>Add Sub-Admin</span>
                      </button>
                    )}
                  </div>

                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-800 text-slate-500 font-bold uppercase text-[10px]">
                        <tr>
                          <th className="py-3.5 px-6">Administrator</th>
                          <th className="py-3.5 px-4">Role / Title</th>
                          <th className="py-3.5 px-4">Allowed Modules</th>
                          <th className="py-3.5 px-4">Status</th>
                          <th className="py-3.5 px-6 text-right">Controls</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {subAdmins.map((sub) => {
                          const isSuper = sub.role === "SUPERADMIN";
                          return (
                            <tr key={sub.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                              <td className="py-3.5 px-6">
                                <p className="font-bold text-slate-900 dark:text-white">{sub.full_name}</p>
                                <p className="text-[11px] text-slate-500 font-mono">{sub.email}</p>
                              </td>
                              <td className="py-3.5 px-4">
                                <span className="text-[11px] font-bold px-2.5 py-0.5 rounded-full bg-indigo-50 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                                  {sub.custom_role || sub.role}
                                </span>
                              </td>
                              <td className="py-3.5 px-4">
                                {isSuper ? (
                                  <span className="text-xs font-bold text-emerald-600">All Modules</span>
                                ) : (
                                  <div className="flex flex-wrap gap-1 max-w-xs">
                                    {(sub.allowed_modules || []).map((m: string) => (
                                      <span key={m} className="text-[10px] font-bold px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                                        {m}
                                      </span>
                                    ))}
                                  </div>
                                )}
                              </td>
                              <td className="py-3.5 px-4">
                                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${sub.status === "ACTIVE" ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                                  {sub.status}
                                </span>
                              </td>
                              <td className="py-3.5 px-6 text-right whitespace-nowrap">
                                {isSuper ? (
                                  <span className="text-[11px] text-slate-400 italic">Protected</span>
                                ) : isSuperAdmin ? (
                                  <div className="inline-flex items-center gap-2">
                                    <button
                                      type="button"
                                      onClick={() => {
                                        setSelectedSubAdminForEdit({ ...sub, allowed_modules: [...(sub.allowed_modules || [])] });
                                        setShowEditSubAdminModal(true);
                                      }}
                                      className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-50 text-indigo-700 border border-indigo-200"
                                    >
                                      Edit Access
                                    </button>
                                    <button
                                      type="button"
                                      onClick={() => handleRevokeSubAdmin(sub.id, sub.email)}
                                      className="p-1.5 rounded-lg text-rose-600 hover:bg-rose-50 border border-rose-200"
                                    >
                                      <Trash2 className="w-3.5 h-3.5" />
                                    </button>
                                  </div>
                                ) : (
                                  <span className="text-[11px] text-slate-400">Super Admin only</span>
                                )}
                              </td>
                            </tr>
                          );
                        })}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* ==============================================================
                TAB 4: ROLES & PERMISSIONS MATRIX
                ============================================================== */}
            {activeTab === "roles" && (
              <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">RBAC Permissions Matrix</h2>
                    <p className="text-xs text-slate-500">Module access boundaries persisted in database.</p>
                  </div>
                  {isSuperAdmin && (
                    <button
                      type="button"
                      onClick={handleSaveMatrixChanges}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700"
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>Save Matrix</span>
                    </button>
                  )}
                </div>

                <div className="overflow-x-auto">
                  <table className="w-full text-center text-xs">
                    <thead>
                      <tr className="border-b border-slate-100 dark:border-slate-800">
                        <th className="py-3 px-3 text-left font-bold text-slate-400 text-[11px] uppercase">Role</th>
                        {(permissionsMatrix.modules || []).map((m: any) => (
                          <th key={m.name} className="py-3 px-2 font-bold text-slate-600 dark:text-slate-300 text-[11px]">
                            {m.name}
                          </th>
                        ))}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100 dark:divide-slate-800/60">
                      {(permissionsMatrix.roles || []).map((r: any) => {
                        const roleMatrix = permissionsMatrix.matrix?.[r.code] || {};
                        return (
                          <tr key={r.code}>
                            <td className="py-3 px-3 text-left font-bold text-slate-800 dark:text-slate-200">
                              {r.name}
                            </td>
                            {(permissionsMatrix.modules || []).map((m: any) => {
                              const allowed = Boolean(roleMatrix[m.name]);
                              return (
                                <td key={m.name} className="py-3 px-2">
                                  <button
                                    type="button"
                                    onClick={() => handleToggleMatrixCell(r.code, m.name)}
                                    disabled={!isSuperAdmin || r.code === "SUPERADMIN"}
                                    className={`w-6 h-6 rounded-full flex items-center justify-center mx-auto ${
                                      allowed ? "bg-emerald-500 text-white" : "bg-slate-200 dark:bg-slate-800 text-slate-400"
                                    }`}
                                  >
                                    {allowed ? <Check className="w-3.5 h-3.5" /> : <Minus className="w-3.5 h-3.5" />}
                                  </button>
                                </td>
                              );
                            })}
                          </tr>
                        );
                      })}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* ==============================================================
                TAB 5: CALLS & LOGS
                ============================================================== */}
            {activeTab === "calls" && (
              <div className="space-y-4">
                <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 flex items-center justify-between shadow-xs">
                  <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">
                    Global Call Records ({filteredCalls.length})
                  </h2>
                  <div className="relative w-72">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={searchCall}
                      onChange={(e) => setSearchCall(e.target.value)}
                      placeholder="Search phone or contact..."
                      className="w-full pl-9 pr-4 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 text-xs outline-none"
                    />
                  </div>
                </div>

                <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-800 text-slate-500 font-bold uppercase text-[10px]">
                        <tr>
                          <th className="py-3.5 px-6">ID & Phone</th>
                          <th className="py-3.5 px-4">Contact</th>
                          <th className="py-3.5 px-4">Provider</th>
                          <th className="py-3.5 px-4">Status</th>
                          <th className="py-3.5 px-4">Duration</th>
                          <th className="py-3.5 px-4">Date</th>
                          <th className="py-3.5 px-6 text-right">Details</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {filteredCalls.length === 0 ? (
                          <tr>
                            <td colSpan={7} className="py-12 text-center text-slate-500">
                              No call records recorded yet.
                            </td>
                          </tr>
                        ) : (
                          filteredCalls.map((c) => (
                            <tr key={c.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                              <td className="py-3 px-6 font-mono">
                                <span className="font-bold">#{c.id}</span>
                                <span className="block text-[11px] text-slate-500">{c.recipient_phone}</span>
                              </td>
                              <td className="py-3 px-4 font-medium">{c.contact?.name || "Direct Dial"}</td>
                              <td className="py-3 px-4 font-mono uppercase text-slate-500">{c.telephony_provider}</td>
                              <td className="py-3 px-4">
                                <span className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${c.status === "COMPLETED" ? "bg-emerald-50 text-emerald-700" : "bg-rose-50 text-rose-700"}`}>
                                  {c.status}
                                </span>
                              </td>
                              <td className="py-3 px-4 font-mono">{c.duration_seconds?.toFixed(1) || 0}s</td>
                              <td className="py-3 px-4 text-slate-500">{c.created_at ? new Date(c.created_at).toLocaleDateString() : "-"}</td>
                              <td className="py-3 px-6 text-right">
                                <button
                                  type="button"
                                  onClick={() => setSelectedCallId(c.id)}
                                  className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-indigo-50 text-indigo-700"
                                >
                                  View
                                </button>
                              </td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* ==============================================================
                TAB 6: AUDIT LOGS
                ============================================================== */}
            {activeTab === "audit" && (
              <div className="space-y-4">
                <div className="bg-white dark:bg-slate-900 p-4 rounded-2xl border border-slate-200 dark:border-slate-800 flex flex-wrap items-center justify-between gap-3 shadow-xs">
                  <div className="flex items-center gap-2.5">
                    <select
                      value={auditActionFilter}
                      onChange={(e) => setAuditActionFilter(e.target.value)}
                      className="px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white dark:bg-slate-900 text-xs font-bold outline-none"
                    >
                      <option value="ALL">All Actions</option>
                      <option value="USER_CREATED_BY_ADMIN">User Created</option>
                      <option value="USER_STATUS_CHANGE">User Status Change</option>
                      <option value="USER_ROLE_CHANGE">User Role Change</option>
                      <option value="SUBADMIN_CREATED">Sub-Admin Created</option>
                      <option value="PERMISSIONS_MATRIX_UPDATED">Matrix Updated</option>
                    </select>
                    <button
                      type="button"
                      onClick={exportAuditLogJson}
                      className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-bold bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-200"
                    >
                      <Download className="w-3.5 h-3.5" />
                      Export JSON
                    </button>
                  </div>

                  <div className="relative w-full sm:w-72">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
                    <input
                      type="text"
                      value={searchAudit}
                      onChange={(e) => setSearchAudit(e.target.value)}
                      placeholder="Search actor or details..."
                      className="w-full pl-9 pr-4 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50 dark:bg-slate-800 text-xs outline-none"
                    />
                  </div>
                </div>

                <div className="bg-white dark:bg-slate-900 rounded-2xl border border-slate-200 dark:border-slate-800 overflow-hidden shadow-xs">
                  <div className="overflow-x-auto">
                    <table className="w-full text-left text-xs">
                      <thead className="bg-slate-50 dark:bg-slate-800/60 border-b border-slate-200 dark:border-slate-800 text-slate-500 font-bold uppercase text-[10px]">
                        <tr>
                          <th className="py-3.5 px-6">Timestamp</th>
                          <th className="py-3.5 px-4">Action</th>
                          <th className="py-3.5 px-4">Actor</th>
                          <th className="py-3.5 px-6">Details</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                        {filteredAudits.length === 0 ? (
                          <tr>
                            <td colSpan={4} className="py-12 text-center text-slate-500">
                              No audit logs recorded yet.
                            </td>
                          </tr>
                        ) : (
                          filteredAudits.map((a) => (
                            <tr key={a.id} className="hover:bg-slate-50/70 dark:hover:bg-slate-800/40">
                              <td className="py-3 px-6 text-slate-500 font-mono text-[11px] whitespace-nowrap">
                                {a.created_at ? new Date(a.created_at).toLocaleString() : "-"}
                              </td>
                              <td className="py-3 px-4 font-mono">
                                <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800">
                                  {a.action}
                                </span>
                              </td>
                              <td className="py-3 px-4 font-medium">{a.actor_email || "System"}</td>
                              <td className="py-3 px-6 text-slate-600 dark:text-slate-400">{a.details}</td>
                            </tr>
                          ))
                        )}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {/* ==============================================================
                TAB 7: SYSTEM SETTINGS (Controlled & Persisted!)
                ============================================================== */}
            {activeTab === "settings" && (
              <form
                onSubmit={handleSaveSystemSettings}
                className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-5 max-w-3xl"
              >
                <div>
                  <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">
                    Platform Safety & Scheduler Settings
                  </h2>
                  <p className="text-xs text-slate-500 mt-0.5">
                    Persisted operational parameters controlled by the Super Administrator.
                  </p>
                </div>

                <div className="divide-y divide-slate-100 dark:divide-slate-800 text-xs">
                  <div className="py-4 flex items-center justify-between gap-4">
                    <div>
                      <p className="font-bold text-slate-900 dark:text-white">Scheduler Polling Cadence (seconds)</p>
                      <p className="text-[11px] text-slate-500">Background worker check interval for scheduled calls</p>
                    </div>
                    <input
                      type="number"
                      min={5}
                      max={300}
                      value={pollInterval}
                      onChange={(e) => setPollInterval(e.target.value)}
                      disabled={!isSuperAdmin}
                      className="w-24 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono disabled:opacity-50"
                    />
                  </div>

                  <div className="py-4 flex items-center justify-between gap-4">
                    <div>
                      <p className="font-bold text-slate-900 dark:text-white">Maximum Call Duration Limit (seconds)</p>
                      <p className="text-[11px] text-slate-500">Hard safety cutoff for outbound automated calls</p>
                    </div>
                    <input
                      type="number"
                      min={30}
                      max={3600}
                      value={maxCallDuration}
                      onChange={(e) => setMaxCallDuration(e.target.value)}
                      disabled={!isSuperAdmin}
                      className="w-24 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-slate-50 dark:bg-slate-800 font-mono disabled:opacity-50"
                    />
                  </div>
                </div>

                {isSuperAdmin && (
                  <div className="pt-2 flex justify-end">
                    <button
                      type="submit"
                      disabled={isSavingSettings}
                      className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50"
                    >
                      <Save className="w-3.5 h-3.5" />
                      <span>{isSavingSettings ? "Saving..." : "Save System Settings"}</span>
                    </button>
                  </div>
                )}
              </form>
            )}

            {/* ==============================================================
                TAB 8: SERVICE HEALTH
                ============================================================== */}
            {activeTab === "health" && (
              <div className="bg-white dark:bg-slate-900 p-6 rounded-2xl border border-slate-200 dark:border-slate-800 shadow-xs space-y-4">
                <div className="flex items-center justify-between">
                  <div>
                    <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">Operational Service Health</h2>
                    <p className="text-xs text-slate-500">Live diagnostics across API, database, scheduler, and telephony.</p>
                  </div>
                  <span className="text-xs font-bold px-3 py-1 rounded-full bg-emerald-50 text-emerald-700 border border-emerald-200">
                    {serviceHealth?.overall_status || "CHECKING"}
                  </span>
                </div>

                <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
                  {(serviceHealth?.services || []).map((srv: any, idx: number) => (
                    <div key={idx} className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/50 dark:bg-slate-800/40 space-y-2 text-xs">
                      <div className="flex items-center justify-between">
                        <span className="font-extrabold text-slate-900 dark:text-white">{srv.name}</span>
                        <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700">
                          {srv.status}
                        </span>
                      </div>
                      <p className="text-slate-600 dark:text-slate-300">{srv.details}</p>
                      {srv.latency_ms !== undefined && srv.latency_ms !== null && (
                        <p className="text-[11px] font-mono text-slate-400">Latency: {srv.latency_ms} ms</p>
                      )}
                    </div>
                  ))}
                </div>
              </div>
            )}
          </div>
        </div>
      </div>

      {/* ADD USER MODAL (Screen 10) */}
      {showAddUserModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-md w-full p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">Add New User</h3>
              <button type="button" onClick={() => setShowAddUserModal(false)}>
                <X className="w-4 h-4 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleCreateUser} className="space-y-3">
              <div>
                <label className="font-bold block mb-1">Full Name *</label>
                <input
                  type="text"
                  required
                  value={newUserForm.full_name}
                  onChange={(e) => setNewUserForm({ ...newUserForm, full_name: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                />
              </div>
              <div>
                <label className="font-bold block mb-1">Email Address *</label>
                <input
                  type="email"
                  required
                  value={newUserForm.email}
                  onChange={(e) => setNewUserForm({ ...newUserForm, email: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                />
              </div>
              <div>
                <label className="font-bold block mb-1">Phone Number</label>
                <input
                  type="tel"
                  value={newUserForm.phone}
                  onChange={(e) => setNewUserForm({ ...newUserForm, phone: e.target.value })}
                  placeholder="+919876543210"
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                />
              </div>
              <div>
                <label className="font-bold block mb-1">Password *</label>
                <input
                  type="password"
                  required
                  minLength={6}
                  value={newUserForm.password}
                  onChange={(e) => setNewUserForm({ ...newUserForm, password: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold block mb-1">Role</label>
                  <select
                    value={newUserForm.role}
                    onChange={(e) => setNewUserForm({ ...newUserForm, role: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                  >
                    <option value="USER">USER</option>
                    {isSuperAdmin && <option value="ADMIN">ADMIN</option>}
                  </select>
                </div>
                <div>
                  <label className="font-bold block mb-1">Status</label>
                  <select
                    value={newUserForm.status}
                    onChange={(e) => setNewUserForm({ ...newUserForm, status: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                  >
                    <option value="ACTIVE">ACTIVE</option>
                    <option value="SUSPENDED">SUSPENDED</option>
                  </select>
                </div>
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowAddUserModal(false)} className="px-4 py-2 rounded-xl text-slate-600 hover:bg-slate-100">
                  Cancel
                </button>
                <button type="submit" disabled={isLoading} className="px-4 py-2 rounded-xl font-bold text-white bg-indigo-600 hover:bg-indigo-700">
                  Create User
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EDIT USER MODAL */}
      {editingUser && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-md w-full p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">Edit User ({editingUser.email})</h3>
              <button type="button" onClick={() => setEditingUser(null)}>
                <X className="w-4 h-4 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleSaveEditUser} className="space-y-3">
              <div>
                <label className="font-bold block mb-1">Full Name</label>
                <input
                  type="text"
                  required
                  value={editingUser.full_name}
                  onChange={(e) => setEditingUser({ ...editingUser, full_name: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                />
              </div>
              <div>
                <label className="font-bold block mb-1">Phone Number</label>
                <input
                  type="tel"
                  value={editingUser.phone || ""}
                  onChange={(e) => setEditingUser({ ...editingUser, phone: e.target.value })}
                  className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                />
              </div>
              <div className="grid grid-cols-2 gap-3">
                <div>
                  <label className="font-bold block mb-1">Status</label>
                  <select
                    value={editingUser.status}
                    onChange={(e) => setEditingUser({ ...editingUser, status: e.target.value })}
                    className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                  >
                    <option value="ACTIVE">ACTIVE</option>
                    <option value="SUSPENDED">SUSPENDED</option>
                  </select>
                </div>
                {isSuperAdmin && (
                  <div>
                    <label className="font-bold block mb-1">Role</label>
                    <select
                      value={editingUser.role}
                      onChange={(e) => setEditingUser({ ...editingUser, role: e.target.value })}
                      className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
                    >
                      <option value="USER">USER</option>
                      <option value="ADMIN">ADMIN</option>
                      <option value="SUPERADMIN">SUPERADMIN</option>
                    </select>
                  </div>
                )}
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setEditingUser(null)} className="px-4 py-2 rounded-xl text-slate-600 hover:bg-slate-100">
                  Cancel
                </button>
                <button type="submit" disabled={isLoading} className="px-4 py-2 rounded-xl font-bold text-white bg-indigo-600 hover:bg-indigo-700">
                  Save Changes
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* CREATE SUB-ADMIN MODAL */}
      {showNewSubAdminModal && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <h3 className="text-sm font-extrabold">Add New Sub-Admin</h3>
              <button type="button" onClick={() => setShowNewSubAdminModal(false)}>
                <X className="w-4 h-4 text-slate-400" />
              </button>
            </div>
            <form onSubmit={handleCreateSubAdmin} className="space-y-3">
              <input
                type="text"
                required
                placeholder="Full Name"
                value={newSubAdminForm.full_name}
                onChange={(e) => setNewSubAdminForm({ ...newSubAdminForm, full_name: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
              />
              <input
                type="email"
                required
                placeholder="Email"
                value={newSubAdminForm.email}
                onChange={(e) => setNewSubAdminForm({ ...newSubAdminForm, email: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
              />
              <input
                type="password"
                required
                minLength={6}
                placeholder="Initial Password"
                value={newSubAdminForm.password}
                onChange={(e) => setNewSubAdminForm({ ...newSubAdminForm, password: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
              />
              <input
                type="text"
                placeholder="Title (e.g. Operations Sub-Admin)"
                value={newSubAdminForm.custom_role}
                onChange={(e) => setNewSubAdminForm({ ...newSubAdminForm, custom_role: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
              />
              <div className="grid grid-cols-2 gap-2 pt-1">
                {ALL_SYSTEM_MODULES.map((mod) => {
                  const checked = newSubAdminForm.allowed_modules.includes(mod.id);
                  return (
                    <label key={mod.id} className="flex items-center gap-2 p-2 rounded-xl border border-slate-200 dark:border-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) =>
                          setNewSubAdminForm({
                            ...newSubAdminForm,
                            allowed_modules: e.target.checked
                              ? [...newSubAdminForm.allowed_modules, mod.id]
                              : newSubAdminForm.allowed_modules.filter((m) => m !== mod.id)
                          })
                        }
                      />
                      <span className="font-bold">{mod.name}</span>
                    </label>
                  );
                })}
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowNewSubAdminModal(false)} className="px-4 py-2 rounded-xl text-slate-600">
                  Cancel
                </button>
                <button type="submit" disabled={isLoading} className="px-4 py-2 rounded-xl font-bold text-white bg-indigo-600 hover:bg-indigo-700">
                  Create Sub-Admin
                </button>
              </div>
            </form>
          </div>
        </div>
      )}

      {/* EDIT SUB-ADMIN MODAL */}
      {showEditSubAdminModal && selectedSubAdminForEdit && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm">
          <div className="bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 rounded-3xl max-w-lg w-full p-6 shadow-2xl space-y-4 text-xs">
            <div className="flex items-center justify-between pb-3 border-b border-slate-100 dark:border-slate-800">
              <h3 className="text-sm font-extrabold">Edit Sub-Admin ({selectedSubAdminForEdit.email})</h3>
              <button type="button" onClick={() => setShowEditSubAdminModal(false)}>
                <X className="w-4 h-4 text-slate-400" />
              </button>
            </div>
            <div className="space-y-3">
              <input
                type="text"
                value={selectedSubAdminForEdit.full_name}
                onChange={(e) => setSelectedSubAdminForEdit({ ...selectedSubAdminForEdit, full_name: e.target.value })}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 outline-none"
              />
              <div className="grid grid-cols-2 gap-2">
                {ALL_SYSTEM_MODULES.map((mod) => {
                  const checked = (selectedSubAdminForEdit.allowed_modules || []).includes(mod.id);
                  return (
                    <label key={mod.id} className="flex items-center gap-2 p-2 rounded-xl border border-slate-200 dark:border-slate-700 cursor-pointer">
                      <input
                        type="checkbox"
                        checked={checked}
                        onChange={(e) => {
                          const cur = selectedSubAdminForEdit.allowed_modules || [];
                          setSelectedSubAdminForEdit({
                            ...selectedSubAdminForEdit,
                            allowed_modules: e.target.checked ? [...cur, mod.id] : cur.filter((m: string) => m !== mod.id)
                          });
                        }}
                      />
                      <span className="font-bold">{mod.name}</span>
                    </label>
                  );
                })}
              </div>
              <div className="flex justify-end gap-2 pt-3">
                <button type="button" onClick={() => setShowEditSubAdminModal(false)} className="px-4 py-2 rounded-xl text-slate-600">
                  Cancel
                </button>
                <button type="button" onClick={handleSaveSubAdminAccess} disabled={isLoading} className="px-4 py-2 rounded-xl font-bold text-white bg-indigo-600 hover:bg-indigo-700">
                  Save Access
                </button>
              </div>
            </div>
          </div>
        </div>
      )}

      {/* CALL DETAILS MODAL */}
      <CallDetailModal
        callLogId={selectedCallId}
        onClose={() => setSelectedCallId(null)}
        onRetrySuccess={loadAdminData}
      />
    </div>
  );
}
