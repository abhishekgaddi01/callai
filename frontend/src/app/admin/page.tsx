"use client";

import React, { useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import {
  Shield,
  Users,
  Calendar,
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
  UserX
} from "lucide-react";
import { ResponsiveContainer, BarChart, Bar, XAxis, YAxis, Tooltip, CartesianGrid } from "recharts";
import { useAuth } from "@/lib/auth-context";
import { api } from "@/lib/api";
import StatCard from "@/components/StatCard";

export default function AdminPage() {
  const { user, isAdmin, isSuperAdmin, isLoading: authLoading } = useAuth();
  const router = useRouter();

  const [metrics, setMetrics] = useState({
    total_users: 0,
    active_users: 0,
    total_schedules: 0,
    total_calls_completed: 0,
    total_calls_failed: 0,
    system_health_status: "HEALTHY",
    provider_status: "CONNECTED"
  });

  const [usersList, setUsersList] = useState<any[]>([]);
  const [auditLogs, setAuditLogs] = useState<any[]>([]);
  const [systemSettings, setSystemSettings] = useState<any[]>([]);
  const [analyticsData, setAnalyticsData] = useState<any | null>(null);

  const [activeTab, setActiveTab] = useState<"users" | "analytics" | "audit" | "settings">("users");
  const [searchUser, setSearchUser] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    if (!authLoading) {
      if (!user) {
        router.push("/login");
        return;
      }
      if (!isAdmin) {
        router.push("/dashboard");
        return;
      }
      loadAdminData();
    }
  }, [user, isAdmin, authLoading]);

  const loadAdminData = async () => {
    setIsLoading(true);
    try {
      const [m, u, a, s, an] = await Promise.all([
        api.getAdminMetrics().catch(() => ({ total_users: 0, active_users: 0, total_schedules: 0, total_calls_completed: 0, total_calls_failed: 0, system_health_status: "HEALTHY", provider_status: "CONNECTED" })),
        api.listUsers().catch(() => []),
        api.listAuditLogs(50).catch(() => []),
        api.listSettings().catch(() => []),
        api.getAnalyticsSummary().catch(() => null)
      ]);
      setMetrics(m);
      setUsersList(u);
      setAuditLogs(a);
      setSystemSettings(s);
      setAnalyticsData(an);
    } catch (e) {
      console.error(e);
    } finally {
      setIsLoading(false);
    }
  };

  const handleToggleUserStatus = async (targetUser: any) => {
    const newStatus = targetUser.status === "ACTIVE" ? "SUSPENDED" : "ACTIVE";
    if (!confirm(`Are you sure you want to change ${targetUser.email} status to ${newStatus}?`)) return;

    try {
      await api.updateUserStatus(targetUser.id, newStatus, "Administrative review");
      setStatusMessage({ type: "success", text: `User ${targetUser.email} is now ${newStatus}` });
      loadAdminData();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e.message || "Failed to update user status" });
    }
  };

  const handleRoleChange = async (userId: number, newRole: string) => {
    if (!isSuperAdmin) {
      alert("Only Super Administrators can modify user roles.");
      return;
    }
    if (!confirm(`Change user role to ${newRole}?`)) return;

    try {
      await api.updateUserRole(userId, newRole);
      setStatusMessage({ type: "success", text: `User role updated to ${newRole}` });
      loadAdminData();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e.message || "Role change failed" });
    }
  };

  const handleSaveSetting = async (key: string, value: string) => {
    if (!isSuperAdmin) {
      alert("Only Super Administrators can update system settings.");
      return;
    }
    try {
      await api.updateSetting(key, value);
      setStatusMessage({ type: "success", text: `Setting '${key}' updated!` });
      loadAdminData();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e.message || "Failed to update setting" });
    }
  };

  if (authLoading || isLoading) {
    return (
      <div className="py-20 text-center space-y-3">
        <div className="w-10 h-10 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-semibold tracking-wide">Loading Admin Panel...</p>
      </div>
    );
  }

  const filteredUsers = usersList.filter(
    (u) =>
      u.email.toLowerCase().includes(searchUser.toLowerCase()) ||
      u.full_name?.toLowerCase().includes(searchUser.toLowerCase())
  );

  return (
    <div className="space-y-8 max-w-6xl mx-auto">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
              <Shield className="w-7 h-7 text-indigo-500" />
              Administrative Dashboard
            </h1>
            <span className="text-[10px] uppercase font-bold px-2 py-0.5 rounded-full bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
              {user?.role}
            </span>
          </div>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Operational governance, user status controls, immutable audit logging, and telephony telemetry.
          </p>
        </div>

        <button
          onClick={loadAdminData}
          className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs font-semibold hover:bg-slate-100 self-start sm:self-center"
        >
          <RefreshCw className="w-3.5 h-3.5" />
          Refresh Data
        </button>
      </div>

      {statusMessage && (
        <div
          className={`p-3.5 rounded-xl text-xs flex items-center gap-2.5 ${
            statusMessage.type === "success"
              ? "bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300"
              : "bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300"
          }`}
        >
          {statusMessage.type === "success" ? <CheckCircle2 className="w-4 h-4 flex-shrink-0" /> : <AlertTriangle className="w-4 h-4 flex-shrink-0" />}
          <span>{statusMessage.text}</span>
        </div>
      )}

      {/* Overview Metric Cards */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Registered Users"
          value={metrics.total_users}
          subtitle={`${metrics.active_users} active`}
          icon={Users}
          color="indigo"
        />
        <StatCard
          title="Total Scheduled Tasks"
          value={metrics.total_schedules}
          subtitle="Enqueued telephony"
          icon={Calendar}
          color="blue"
        />
        <StatCard
          title="Calls Dispatched"
          value={metrics.total_calls_completed}
          subtitle={`${metrics.total_calls_failed} carrier failures`}
          icon={PhoneCall}
          color="emerald"
        />
        <StatCard
          title="System Health"
          value={metrics.system_health_status}
          subtitle={`Provider: ${metrics.provider_status}`}
          icon={Activity}
          color="amber"
        />
      </div>

      {/* Tabs */}
      <div className="flex items-center gap-1 border-b border-slate-200 dark:border-slate-800 pb-2">
        <button
          onClick={() => setActiveTab("users")}
          className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
            activeTab === "users"
              ? "bg-brand-600 text-white shadow-glow"
              : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          }`}
        >
          <Users className="w-3.5 h-3.5" />
          User Management ({usersList.length})
        </button>

        <button
          onClick={() => setActiveTab("analytics")}
          className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
            activeTab === "analytics"
              ? "bg-brand-600 text-white shadow-glow"
              : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          }`}
        >
          <Activity className="w-3.5 h-3.5" />
          System Analytics
        </button>

        <button
          onClick={() => setActiveTab("audit")}
          className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
            activeTab === "audit"
              ? "bg-brand-600 text-white shadow-glow"
              : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          }`}
        >
          <FileText className="w-3.5 h-3.5" />
          Audit Logs ({auditLogs.length})
        </button>

        <button
          onClick={() => setActiveTab("settings")}
          className={`flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold transition-colors ${
            activeTab === "settings"
              ? "bg-brand-600 text-white shadow-glow"
              : "text-slate-600 dark:text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
          }`}
        >
          <Sliders className="w-3.5 h-3.5" />
          System Settings
        </button>
      </div>

      {/* Tab 1: Users */}
      {activeTab === "users" && (
        <div className="glass-card p-6 space-y-4">
          <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              User Accounts & Role Permissions
            </h3>
            <div className="relative w-full sm:w-64">
              <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
              <input
                type="text"
                value={searchUser}
                onChange={(e) => setSearchUser(e.target.value)}
                placeholder="Search user email or name..."
                className="w-full pl-8 pr-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
              />
            </div>
          </div>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-100/60 dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 font-bold uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="p-3 rounded-l-xl">User</th>
                  <th className="p-3">Role</th>
                  <th className="p-3">Status</th>
                  <th className="p-3">Language</th>
                  <th className="p-3">Registered</th>
                  <th className="p-3 text-right rounded-r-xl">Actions</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
                {filteredUsers.map((u) => (
                  <tr key={u.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-900/40">
                    <td className="p-3 font-medium text-slate-900 dark:text-white">
                      <div>{u.full_name}</div>
                      <div className="text-[11px] text-slate-500 font-mono">{u.email}</div>
                    </td>
                    <td className="p-3">
                      {isSuperAdmin && u.id !== user?.id ? (
                        <select
                          value={u.role}
                          onChange={(e) => handleRoleChange(u.id, e.target.value)}
                          className="px-2 py-0.5 rounded-md border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-[11px] font-bold"
                        >
                          <option value="USER">USER</option>
                          <option value="ADMIN">ADMIN</option>
                          <option value="SUPERADMIN">SUPERADMIN</option>
                        </select>
                      ) : (
                        <span className="font-bold text-[10px] px-2 py-0.5 rounded-full bg-slate-100 text-slate-700 dark:bg-slate-800 dark:text-slate-300">
                          {u.role}
                        </span>
                      )}
                    </td>
                    <td className="p-3">
                      <span
                        className={`font-bold text-[10px] px-2 py-0.5 rounded-full ${
                          u.status === "ACTIVE"
                            ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300"
                            : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300"
                        }`}
                      >
                        {u.status}
                      </span>
                    </td>
                    <td className="p-3 uppercase font-semibold text-slate-500 text-[11px]">
                      {u.preferred_language}
                    </td>
                    <td className="p-3 text-slate-500 text-[11px]">
                      {new Date(u.created_at).toLocaleDateString()}
                    </td>
                    <td className="p-3 text-right">
                      {u.id !== user?.id && (
                        <button
                          onClick={() => handleToggleUserStatus(u)}
                          className={`px-2.5 py-1 rounded-lg text-xs font-semibold ${
                            u.status === "ACTIVE"
                              ? "text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                              : "text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/40"
                          }`}
                        >
                          {u.status === "ACTIVE" ? "Suspend" : "Reactivate"}
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 2: System Analytics */}
      {activeTab === "analytics" && (
        <div className="glass-card p-6 space-y-6">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            7-Day Operational Telephony Trend
          </h3>

          {analyticsData?.activity_trend && (
            <div className="h-64 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={analyticsData.activity_trend}>
                  <CartesianGrid strokeDasharray="3 3" opacity={0.2} />
                  <XAxis dataKey="date" stroke="#94a3b8" fontSize={11} />
                  <YAxis stroke="#94a3b8" fontSize={11} />
                  <Tooltip
                    contentStyle={{
                      backgroundColor: "#0f172a",
                      borderColor: "#334155",
                      borderRadius: "0.75rem",
                      color: "#fff",
                      fontSize: "12px"
                    }}
                  />
                  <Bar dataKey="calls_completed" name="Completed Calls" fill="#10b981" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="calls_scheduled" name="Scheduled Calls" fill="#6366f1" radius={[4, 4, 0, 0]} />
                  <Bar dataKey="calls_failed" name="Failed Calls" fill="#ef4444" radius={[4, 4, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          )}

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-4 border-t border-slate-200 dark:border-slate-800">
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
              <p className="text-[10px] uppercase font-bold text-slate-500">All-Time Call Volume</p>
              <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                {analyticsData?.total_calls_all_time || 0}
              </p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
              <p className="text-[10px] uppercase font-bold text-slate-500">Overall Completion Rate</p>
              <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                {analyticsData?.completion_rate_percent || 0}%
              </p>
            </div>
            <div className="p-3 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
              <p className="text-[10px] uppercase font-bold text-slate-500">Average Call Duration</p>
              <p className="text-xl font-extrabold text-slate-900 dark:text-white mt-1">
                {analyticsData?.average_duration_seconds || 0}s
              </p>
            </div>
          </div>
        </div>
      )}

      {/* Tab 3: Audit Logs */}
      {activeTab === "audit" && (
        <div className="glass-card p-6 space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            Immutable Administrative Audit Trail
          </h3>

          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead className="bg-slate-100/60 dark:bg-slate-800/60 text-slate-600 dark:text-slate-300 font-bold uppercase tracking-wider text-[10px]">
                <tr>
                  <th className="p-3 rounded-l-xl">Timestamp</th>
                  <th className="p-3">Actor Email</th>
                  <th className="p-3">Action</th>
                  <th className="p-3">Target</th>
                  <th className="p-3 rounded-r-xl">Details</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-200 dark:divide-slate-800 font-mono">
                {auditLogs.map((log) => (
                  <tr key={log.id} className="hover:bg-slate-50/50 dark:hover:bg-slate-900/40">
                    <td className="p-3 text-slate-500 text-[11px]">
                      {new Date(log.created_at).toLocaleString("en-IN")}
                    </td>
                    <td className="p-3 text-slate-900 dark:text-white font-medium">
                      {log.actor_email || "System / Bootstrap"}
                    </td>
                    <td className="p-3">
                      <span className="font-bold text-[10px] px-2 py-0.5 rounded-md bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
                        {log.action}
                      </span>
                    </td>
                    <td className="p-3 text-slate-500 text-[11px]">
                      {log.target_type}:{log.target_id}
                    </td>
                    <td className="p-3 text-slate-700 dark:text-slate-300 text-[11px] font-sans">
                      {log.details}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Tab 4: System Settings */}
      {activeTab === "settings" && (
        <div className="glass-card p-6 space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white">
            System Configuration Key-Value Store
          </h3>

          <div className="space-y-3">
            {systemSettings.length === 0 ? (
              <p className="text-xs text-slate-500 py-4">No custom settings configured yet.</p>
            ) : (
              systemSettings.map((s) => (
                <div
                  key={s.key}
                  className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex items-center justify-between gap-4"
                >
                  <div>
                    <p className="text-xs font-bold font-mono text-slate-900 dark:text-white">
                      {s.key}
                    </p>
                    <p className="text-[11px] text-slate-500">{s.description || "System Setting"}</p>
                  </div>
                  <input
                    type="text"
                    defaultValue={s.value}
                    onBlur={(e) => handleSaveSetting(s.key, e.target.value)}
                    className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-mono w-48 text-right focus:ring-2 focus:ring-brand-500 outline-none"
                  />
                </div>
              ))
            )}
          </div>
        </div>
      )}
    </div>
  );
}
