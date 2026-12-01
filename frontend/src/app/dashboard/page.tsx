"use client";

import React, { useState, useEffect, useCallback } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  PhoneCall,
  Calendar,
  Sparkles,
  Mic,
  Users,
  CheckCircle2,
  Clock,
  ArrowRight,
  TrendingUp,
  AlertTriangle,
  FileText,
  RotateCcw,
  Plus,
  Languages,
  Volume2,
  ExternalLink,
  Shield,
  ShieldCheck,
  Layers,
  ChevronRight,
  UserPlus,
  Play,
  RefreshCw,
  Lock,
  LogIn,
  Key
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { api } from "@/lib/api";
import StatCard from "@/components/StatCard";
import EmptyState from "@/components/EmptyState";
import TranscriptModal from "@/components/TranscriptModal";
import DashboardSidebar from "@/components/DashboardSidebar";
import QuickAddContactModal from "@/components/QuickAddContactModal";

interface DashboardStats {
  total_contacts: number;
  upcoming_calls: number;
  completed_calls: number;
  failed_calls: number;
  total_calls: number;
  success_rate_percent: number;
  total_duration_minutes: number;
}

interface UpcomingCall {
  id: number;
  contact_id: number;
  contact_name: string;
  contact_phone_masked: string;
  message_id?: number | null;
  message_title?: string | null;
  message_preview?: string | null;
  scheduled_time: string;
  timezone: string;
  language: string;
  voice_identifier: string;
  status: string;
  can_cancel: boolean;
}

interface RecentActivity {
  id: string;
  activity_type: string;
  title: string;
  description: string;
  timestamp: string;
  metadata?: any;
}

interface RecentContact {
  id: number;
  name: string;
  phone_masked: string;
  email?: string | null;
  relationship_type: string;
  preferred_language: string;
  created_at: string;
}

interface VoiceSummaryData {
  preferred_voice: string;
  preferred_language: string;
  total_audio_assets: number;
  has_voice_assets: boolean;
  available_voices_count: number;
}

export default function DashboardPage() {
  const { user, isAdmin, isSuperAdmin, login, isLoading: authLoading } = useAuth();
  const router = useRouter();

  // Dashboard Data State
  const [stats, setStats] = useState<DashboardStats>({
    total_contacts: 0,
    upcoming_calls: 0,
    completed_calls: 0,
    failed_calls: 0,
    total_calls: 0,
    success_rate_percent: 0,
    total_duration_minutes: 0,
  });
  const [upcomingCalls, setUpcomingCalls] = useState<UpcomingCall[]>([]);
  const [recentActivities, setRecentActivities] = useState<RecentActivity[]>([]);
  const [recentContacts, setRecentContacts] = useState<RecentContact[]>([]);
  const [voiceSummary, setVoiceSummary] = useState<VoiceSummaryData>({
    preferred_voice: "alloy",
    preferred_language: "en",
    total_audio_assets: 0,
    has_voice_assets: false,
    available_voices_count: 5,
  });

  const [isLoading, setIsLoading] = useState(true);
  const [isRefreshing, setIsRefreshing] = useState(false);
  const [loadError, setLoadError] = useState<string | null>(null);

  // Modals & Interactivity
  const [isAddContactOpen, setIsAddContactOpen] = useState(false);
  const [selectedLogForTranscript, setSelectedLogForTranscript] = useState<any | null>(null);

  // Admin Authentication State for Footer Login
  const [adminEmail, setAdminEmail] = useState("abhishekpatrot30@gmail.com");
  const [adminPassword, setAdminPassword] = useState("Abhi@1234");
  const [isAdminAuthenticating, setIsAdminAuthenticating] = useState(false);
  const [adminAuthError, setAdminAuthError] = useState<string | null>(null);
  const [adminAuthSuccess, setAdminAuthSuccess] = useState<string | null>(null);
  const [showAdminLoginForm, setShowAdminLoginForm] = useState(false);

  const handleAdminAuthenticate = async (e?: React.FormEvent) => {
    if (e) e.preventDefault();
    if (!adminEmail.trim() || !adminPassword.trim()) {
      setAdminAuthError("Please provide both admin email and password.");
      return;
    }

    setIsAdminAuthenticating(true);
    setAdminAuthError(null);
    setAdminAuthSuccess(null);

    try {
      const res = await api.login({
        email: adminEmail.trim(),
        password: adminPassword,
      });

      if (res.user.role !== "ADMIN" && res.user.role !== "SUPERADMIN") {
        setAdminAuthError("This account does not have Administrator or Super-Admin privileges.");
        setIsAdminAuthenticating(false);
        return;
      }

      login(res.access_token, res.user);
      setAdminAuthSuccess(
        `Authenticated as ${res.user.full_name} (${res.user.role}). Redirecting to Admin Hub...`
      );
      setTimeout(() => {
        router.push("/admin");
      }, 700);
    } catch (err: any) {
      console.error("Admin authentication error:", err);
      setAdminAuthError(
        err.message || "Invalid administrator credentials. Please check your email and password."
      );
    } finally {
      setIsAdminAuthenticating(false);
    }
  };

  const loadDashboardData = useCallback(async (showRefreshing = false) => {
    if (showRefreshing) setIsRefreshing(true);
    setLoadError(null);

    try {
      // Fetch comprehensive authenticated dashboard overview
      const data = await api.getDashboardOverview();
      if (data) {
        if (data.statistics) setStats(data.statistics);
        if (data.upcoming_calls) setUpcomingCalls(data.upcoming_calls);
        if (data.recent_activity) setRecentActivities(data.recent_activity);
        if (data.recent_contacts) setRecentContacts(data.recent_contacts);
        if (data.voice_summary) setVoiceSummary(data.voice_summary);
      }
    } catch (err: any) {
      console.error("Dashboard overview error:", err);
      // Fallback to individual endpoints if available
      try {
        const [m, s, c] = await Promise.all([
          api.getCallMetrics().catch(() => null),
          api.listSchedules().catch(() => []),
          api.listContacts("", 0, 5).catch(() => []),
        ]);
        if (m) {
          setStats((prev) => ({
            ...prev,
            upcoming_calls: m.scheduled_pending || 0,
            completed_calls: m.completed_calls || 0,
            failed_calls: m.failed_calls || 0,
            total_calls: m.total_calls || 0,
            success_rate_percent: m.success_rate_percent || 0,
            total_duration_minutes: m.total_duration_minutes || 0,
          }));
        }
      } catch (innerErr) {
        setLoadError("Unable to connect to the backend server. Please verify your connection.");
      }
    } finally {
      setIsLoading(false);
      setIsRefreshing(false);
    }
  }, []);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
      return;
    }

    if (user && !user.onboarding_completed) {
      router.push("/onboarding");
      return;
    }

    if (user) {
      loadDashboardData();
    }
  }, [user, authLoading, router, loadDashboardData]);

  const handleCancelCall = async (id: number) => {
    if (!confirm("Are you sure you want to cancel this scheduled call?")) return;
    try {
      await api.cancelSchedule(id);
      await loadDashboardData(true);
    } catch (e: any) {
      alert(e.message || "Failed to cancel call schedule.");
    }
  };

  const formatRelativeTime = (dateString: string): string => {
    try {
      const date = new Date(dateString);
      const now = new Date();
      const diffSec = Math.floor((now.getTime() - date.getTime()) / 1000);
      if (diffSec < 60) return "Just now";
      if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
      if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
      if (diffSec < 604800) return `${Math.floor(diffSec / 86400)}d ago`;
      return date.toLocaleDateString("en-IN", { month: "short", day: "numeric" });
    } catch {
      return dateString;
    }
  };

  const getGreeting = () => {
    const hour = new Date().getHours();
    if (hour < 12) return "Good Morning";
    if (hour < 17) return "Good Afternoon";
    return "Good Evening";
  };

  const getTodayFormatted = () => {
    return new Date().toLocaleDateString("en-IN", {
      weekday: "long",
      year: "numeric",
      month: "long",
      day: "numeric",
      timeZone: user?.timezone || "Asia/Kolkata",
    });
  };

  const langNames: Record<string, string> = {
    en: "English",
    kn: "ಕನ್ನಡ (Kannada)",
    hi: "हिंदी (Hindi)",
  };

  if (authLoading || (isLoading && !user)) {
    return (
      <div className="py-24 text-center space-y-4">
        <div className="w-10 h-10 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-semibold tracking-wide">
          Loading your personal workspace...
        </p>
      </div>
    );
  }

  return (
    <div className="flex flex-col lg:flex-row gap-6">
      {/* Desktop Sidebar + Mobile Header Navigation */}
      <DashboardSidebar onQuickAddContact={() => setIsAddContactOpen(true)} />

      {/* Main Dashboard Content Area */}
      <div className="flex-1 min-w-0 space-y-6">
        {/* Welcome Section */}
        <div className="glass-card p-6 sm:p-7 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 shadow-card relative overflow-hidden">
          <div className="flex flex-col lg:flex-row lg:items-center lg:justify-between gap-4">
            <div className="space-y-1.5">
              <div className="flex items-center gap-2">
                <span className="inline-flex items-center px-2.5 py-0.5 rounded-md text-[11px] font-semibold bg-brand-50 dark:bg-brand-950/60 text-brand-700 dark:text-brand-300 border border-brand-200/60 dark:border-brand-800/60">
                  {getTodayFormatted()}
                </span>
                <span className="text-xs text-slate-300 dark:text-slate-700">·</span>
                <span className="text-xs text-slate-500 dark:text-slate-400 font-medium">
                  {user?.phone || "Active Workspace"}
                </span>
              </div>
              <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                {getGreeting()}, {user?.full_name?.split(" ")[0] || "there"}
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Let&apos;s make your voice heard today! Monitor real-time call dispatches, schedules, and activity.
              </p>
            </div>

            {/* Welcome Action Buttons */}
            <div className="flex flex-wrap items-center gap-2.5">
              <button
                onClick={() => loadDashboardData(true)}
                disabled={isRefreshing}
                className="p-2.5 rounded-xl border border-slate-200 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-600 dark:text-slate-300 transition-colors shadow-2xs"
                title="Refresh dashboard records"
              >
                <RefreshCw className={`w-4 h-4 ${isRefreshing ? "animate-spin text-brand-500" : ""}`} />
              </button>

              <button
                onClick={() => setIsAddContactOpen(true)}
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 shadow-2xs transition-all"
              >
                <UserPlus className="w-3.5 h-3.5 text-brand-500" />
                <span>Add Contact</span>
              </button>

              <Link
                href="/schedules"
                className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 bg-white dark:bg-slate-800 border border-slate-200 dark:border-slate-700 hover:bg-slate-50 dark:hover:bg-slate-700 shadow-2xs transition-all"
              >
                <Calendar className="w-3.5 h-3.5 text-blue-600 dark:text-blue-400" />
                <span>Schedule Call</span>
              </Link>

              <Link
                href="/composer"
                className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-slate-900 hover:bg-slate-800 dark:bg-brand-600 dark:hover:bg-brand-500 shadow-xs transition-all"
              >
                <Sparkles className="w-3.5 h-3.5 text-brand-300" />
                <span>Create Message</span>
              </Link>
            </div>
          </div>
        </div>

        {/* Error State Banner if needed */}
        {loadError && (
          <div className="p-4 rounded-2xl bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-900 text-rose-700 dark:text-rose-300 text-xs flex items-center justify-between">
            <div className="flex items-center gap-2">
              <AlertTriangle className="w-4 h-4 shrink-0" />
              <span>{loadError}</span>
            </div>
            <button
              onClick={() => loadDashboardData(true)}
              className="px-3 py-1 rounded-lg bg-rose-600 text-white font-semibold hover:bg-rose-500 transition-colors"
            >
              Retry
            </button>
          </div>
        )}

        {/* Quick Actions Row matching Screen 4 (New Message | Record Voice | Schedule Call) */}
        <div className="grid grid-cols-1 sm:grid-cols-3 gap-3.5">
          <Link
            href="/composer"
            className="glass-card p-4 rounded-2xl border border-indigo-200/80 dark:border-indigo-900/50 bg-indigo-50/40 dark:bg-indigo-950/30 hover:border-indigo-400 transition-all flex items-center gap-3.5 group"
          >
            <div className="w-10 h-10 rounded-xl bg-indigo-600 text-white flex items-center justify-center shadow-xs group-hover:scale-105 transition-transform">
              <Sparkles className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-bold text-slate-900 dark:text-white">New Message</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">AI Voice • KN / EN / HI</p>
            </div>
          </Link>

          <Link
            href="/voices"
            className="glass-card p-4 rounded-2xl border border-emerald-200/80 dark:border-emerald-900/50 bg-emerald-50/40 dark:bg-emerald-950/30 hover:border-emerald-400 transition-all flex items-center gap-3.5 group"
          >
            <div className="w-10 h-10 rounded-xl bg-emerald-600 text-white flex items-center justify-center shadow-xs group-hover:scale-105 transition-transform">
              <Mic className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-bold text-slate-900 dark:text-white">Record Voice</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">Your Own Voice Studio</p>
            </div>
          </Link>

          <Link
            href="/schedules"
            className="glass-card p-4 rounded-2xl border border-purple-200/80 dark:border-purple-900/50 bg-purple-50/40 dark:bg-purple-950/30 hover:border-purple-400 transition-all flex items-center gap-3.5 group"
          >
            <div className="w-10 h-10 rounded-xl bg-purple-600 text-white flex items-center justify-center shadow-xs group-hover:scale-105 transition-transform">
              <Calendar className="w-5 h-5" />
            </div>
            <div>
              <p className="text-xs font-bold text-slate-900 dark:text-white">Schedule Call</p>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">Pick Time & Language</p>
            </div>
          </Link>
        </div>

        {/* 4 Statistics Cards (Pure Database Counts) */}
        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5 sm:gap-4">
          <StatCard
            title="Total Contacts"
            value={stats.total_contacts}
            subtitle={stats.total_contacts === 0 ? "No contacts yet" : "Saved in address book"}
            icon={Users}
            color="indigo"
          />
          <StatCard
            title="Upcoming Calls"
            value={stats.upcoming_calls}
            subtitle={stats.upcoming_calls === 0 ? "No pending calls" : "Scheduled dispatch"}
            icon={Calendar}
            color="blue"
          />
          <StatCard
            title="Completed Calls"
            value={stats.completed_calls}
            subtitle={`${stats.total_duration_minutes} min duration`}
            icon={CheckCircle2}
            color="emerald"
          />
          <StatCard
            title="Failed Calls"
            value={stats.failed_calls}
            subtitle={`Success rate: ${stats.success_rate_percent}%`}
            icon={AlertTriangle}
            color="rose"
          />
        </div>

        {/* Two Column Grid: Upcoming Calls & Recent Activity */}
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          {/* Upcoming Scheduled Calls */}
          <div className="glass-card p-6 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 shadow-card flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-3 border-b border-slate-200/70 dark:border-slate-800/70">
                <div className="flex items-center gap-2">
                  <div className="w-7 h-7 rounded-lg bg-blue-50 dark:bg-blue-950/50 text-blue-600 flex items-center justify-center">
                    <Calendar className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Upcoming Scheduled Calls
                    </h3>
                    <p className="text-[10px] text-slate-400">
                      Real pending dispatches in {user?.timezone || "Asia/Kolkata"}
                    </p>
                  </div>
                </div>
                <Link
                  href="/schedules"
                  className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1"
                >
                  <span>View all</span>
                  <ChevronRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              {isLoading ? (
                <div className="py-8 space-y-3">
                  <div className="h-16 bg-slate-100 dark:bg-slate-800/60 rounded-xl animate-pulse" />
                  <div className="h-16 bg-slate-100 dark:bg-slate-800/60 rounded-xl animate-pulse" />
                </div>
              ) : upcomingCalls.length === 0 ? (
                <EmptyState
                  icon={Calendar}
                  title="No upcoming calls"
                  description="You have no calls scheduled right now. Schedule your first automated voice call."
                  actionText="Schedule Your First Call"
                  actionHref="/schedules"
                />
              ) : (
                <div className="space-y-3 mt-4">
                  {upcomingCalls.map((item) => (
                    <div
                      key={item.id}
                      className="p-3.5 rounded-2xl border border-slate-200/80 dark:border-slate-800/80 bg-white/50 dark:bg-slate-900/40 hover:border-brand-300 dark:hover:border-brand-700 transition-colors"
                    >
                      <div className="flex items-start justify-between gap-3">
                        <div className="min-w-0">
                          <div className="flex items-center gap-2 flex-wrap">
                            <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
                              {item.contact_name}
                            </p>
                            <span className="text-[10px] font-mono text-slate-500 dark:text-slate-400">
                              {item.contact_phone_masked}
                            </span>
                            <span className="text-[9px] font-bold px-1.5 py-0.2 rounded-full uppercase bg-blue-100 dark:bg-blue-950 text-blue-700 dark:text-blue-300">
                              {item.status}
                            </span>
                          </div>

                          {item.message_preview && (
                            <p className="text-[11px] text-slate-600 dark:text-slate-300 mt-1 line-clamp-1 italic">
                              &ldquo;{item.message_preview}&rdquo;
                            </p>
                          )}

                          <div className="flex items-center gap-3 text-[10px] text-slate-500 mt-2 flex-wrap">
                            <span className="flex items-center gap-1">
                              <Clock className="w-3 h-3 text-brand-500" />
                              {new Date(item.scheduled_time).toLocaleString("en-IN", {
                                month: "short",
                                day: "numeric",
                                hour: "2-digit",
                                minute: "2-digit",
                                timeZone: item.timezone || "Asia/Kolkata",
                              })}
                            </span>
                            <span>•</span>
                            <span>Lang: {item.language.toUpperCase()}</span>
                            <span>•</span>
                            <span>Voice: {item.voice_identifier}</span>
                          </div>
                        </div>

                        {item.can_cancel && (
                          <button
                            onClick={() => handleCancelCall(item.id)}
                            className="text-[11px] font-semibold text-rose-500 hover:text-rose-700 hover:bg-rose-50 dark:hover:bg-rose-950/50 px-2 py-1 rounded-lg transition-colors shrink-0"
                          >
                            Cancel
                          </button>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* Recent Activity Timeline */}
          <div className="glass-card p-6 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 shadow-card flex flex-col justify-between">
            <div>
              <div className="flex items-center justify-between pb-3 border-b border-slate-200/70 dark:border-slate-800/70">
                <div className="flex items-center gap-2">
                  <div className="w-7 h-7 rounded-lg bg-emerald-50 dark:bg-emerald-950/50 text-emerald-600 flex items-center justify-center">
                    <TrendingUp className="w-4 h-4" />
                  </div>
                  <div>
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                      Recent Activity
                    </h3>
                    <p className="text-[10px] text-slate-400">
                      Genuine events logged across your workspace
                    </p>
                  </div>
                </div>
                <Link
                  href="/history"
                  className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1"
                >
                  <span>Full history</span>
                  <ChevronRight className="w-3.5 h-3.5" />
                </Link>
              </div>

              {isLoading ? (
                <div className="py-8 space-y-3">
                  <div className="h-14 bg-slate-100 dark:bg-slate-800/60 rounded-xl animate-pulse" />
                  <div className="h-14 bg-slate-100 dark:bg-slate-800/60 rounded-xl animate-pulse" />
                </div>
              ) : recentActivities.length === 0 ? (
                <EmptyState
                  icon={PhoneCall}
                  title="No activity yet"
                  description="Your activity will appear here when you start using CallMate AI."
                  actionText="Write Your First Message"
                  actionHref="/composer"
                />
              ) : (
                <div className="space-y-3 mt-4">
                  {recentActivities.map((act) => {
                    const isCompleted = act.activity_type === "CALL_COMPLETED";
                    const isFailed = act.activity_type === "CALL_FAILED";
                    const isCancelled = act.activity_type === "CALL_CANCELLED";
                    const isScheduled = act.activity_type === "CALL_SCHEDULED";
                    const isContact = act.activity_type === "CONTACT_ADDED";

                    return (
                      <div
                        key={act.id}
                        className="p-3 rounded-2xl border border-slate-200/70 dark:border-slate-800/70 bg-white/40 dark:bg-slate-900/30 flex items-start gap-3"
                      >
                        <div
                          className={`w-8 h-8 rounded-xl shrink-0 flex items-center justify-center mt-0.5 ${
                            isCompleted
                              ? "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60"
                              : isFailed
                              ? "bg-rose-50 text-rose-600 dark:bg-rose-950/60"
                              : isCancelled
                              ? "bg-amber-50 text-amber-600 dark:bg-amber-950/60"
                              : isScheduled
                              ? "bg-blue-50 text-blue-600 dark:bg-blue-950/60"
                              : isContact
                              ? "bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60"
                              : "bg-purple-50 text-purple-600 dark:bg-purple-950/60"
                          }`}
                        >
                          {isCompleted ? (
                            <CheckCircle2 className="w-4 h-4" />
                          ) : isFailed ? (
                            <AlertTriangle className="w-4 h-4" />
                          ) : isCancelled ? (
                            <RotateCcw className="w-4 h-4" />
                          ) : isScheduled ? (
                            <Calendar className="w-4 h-4" />
                          ) : isContact ? (
                            <Users className="w-4 h-4" />
                          ) : (
                            <Sparkles className="w-4 h-4" />
                          )}
                        </div>
                        <div className="min-w-0 flex-1">
                          <div className="flex items-center justify-between gap-2">
                            <p className="text-xs font-bold text-slate-900 dark:text-white truncate">
                              {act.title}
                            </p>
                            <span className="text-[10px] text-slate-400 shrink-0">
                              {formatRelativeTime(act.timestamp)}
                            </span>
                          </div>
                          <p className="text-[11px] text-slate-600 dark:text-slate-400 mt-0.5">
                            {act.description}
                          </p>
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>
          </div>
        </div>

        {/* Dashboard Footer - Platform Administration & Admin Authentication */}
        <div className="mt-8 pt-6 pb-4 border-t border-slate-200/90 dark:border-slate-800/80">
          {isAdmin || isSuperAdmin ? (
            <div className="glass-card p-6 sm:p-7 rounded-3xl border border-indigo-200/80 dark:border-indigo-900/60 shadow-xs bg-indigo-50/30 dark:bg-slate-900/60">
              <div className="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-5">
                <div className="flex items-center gap-4">
                  <div className="w-12 h-12 rounded-2xl bg-indigo-600 text-white flex items-center justify-center shrink-0 shadow-xs">
                    <ShieldCheck className="w-6 h-6" />
                  </div>
                  <div>
                    <div className="flex items-center gap-2 flex-wrap">
                      <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                        Platform Administration Session
                      </h4>
                      <span className="px-2.5 py-0.5 rounded-full text-[10px] font-bold bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300 border border-indigo-200 dark:border-indigo-800">
                        {isSuperAdmin ? "1 Main Admin (Primary Super Admin)" : "Sub-Admin"}
                      </span>
                    </div>
                    <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
                      Authenticated as <span className="font-semibold text-slate-800 dark:text-slate-200">{user?.full_name}</span> ({user?.email}). Full access to Sub-Admins, Permissions Matrix, Telemetry & Audit Logs.
                    </p>
                  </div>
                </div>

                <div className="flex items-center gap-3 shrink-0 w-full sm:w-auto">
                  <Link
                    href="/admin"
                    className="flex-1 sm:flex-initial inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-xs transition-all hover:scale-[1.02]"
                  >
                    <ShieldCheck className="w-4 h-4" />
                    <span>Open Admin Hub</span>
                    <ChevronRight className="w-3.5 h-3.5" />
                  </Link>
                </div>
              </div>
            </div>
          ) : (
            <div className="glass-card p-6 sm:p-7 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 shadow-card bg-white/70 dark:bg-slate-900/60">
              <div className="flex flex-col lg:flex-row lg:items-start lg:justify-between gap-6">
                {/* Information Header */}
                <div className="space-y-2 lg:max-w-md">
                  <div className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-2xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 border border-indigo-200/60 dark:border-indigo-800/60 flex items-center justify-center shrink-0">
                      <Shield className="w-4 h-4" />
                    </div>
                    <div>
                      <h4 className="text-sm font-bold text-slate-900 dark:text-white">
                        Admin Login & Authentication
                      </h4>
                      <p className="text-[11px] text-slate-400">
                        Platform Administration & Access Control Portal
                      </p>
                    </div>
                  </div>
                  <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
                    Authenticate as the <strong>1 Main Admin</strong> (Primary Super Administrator) or a designated <strong>Sub-Admin</strong> to manage users, configure permissions, and monitor system telemetry.
                  </p>
                  <div className="pt-1 flex items-center gap-2 text-[11px] text-slate-400">
                    <span className="font-semibold text-slate-600 dark:text-slate-300">Protected Endpoint:</span>
                    <span className="font-mono text-[10px] px-2 py-0.5 rounded bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-400">
                      /api/v1/admin/*
                    </span>
                  </div>
                </div>

                {/* Authentication Form directly in footer */}
                <form onSubmit={handleAdminAuthenticate} className="flex-1 lg:max-w-xl space-y-3">
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <div>
                      <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">
                        Admin Email
                      </label>
                      <input
                        type="email"
                        value={adminEmail}
                        onChange={(e) => setAdminEmail(e.target.value)}
                        placeholder="abhishekpatrot30@gmail.com"
                        required
                        className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:ring-2 focus:ring-indigo-500 outline-none transition-all font-medium"
                      />
                    </div>
                    <div>
                      <label className="block text-[11px] font-bold text-slate-700 dark:text-slate-300 mb-1">
                        Admin Password
                      </label>
                      <input
                        type="password"
                        value={adminPassword}
                        onChange={(e) => setAdminPassword(e.target.value)}
                        placeholder="••••••••"
                        required
                        className="w-full px-3.5 py-2.5 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-800 text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:ring-2 focus:ring-indigo-500 outline-none transition-all font-medium"
                      />
                    </div>
                  </div>

                  {adminAuthError && (
                    <div className="p-3 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-900/60 text-rose-700 dark:text-rose-300 text-xs flex items-center gap-2">
                      <AlertTriangle className="w-4 h-4 shrink-0" />
                      <span>{adminAuthError}</span>
                    </div>
                  )}

                  {adminAuthSuccess && (
                    <div className="p-3 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-900/60 text-emerald-700 dark:text-emerald-300 text-xs flex items-center gap-2">
                      <CheckCircle2 className="w-4 h-4 shrink-0" />
                      <span>{adminAuthSuccess}</span>
                    </div>
                  )}

                  <div className="flex flex-wrap items-center justify-between gap-3 pt-1">
                    <button
                      type="button"
                      onClick={() => {
                        setAdminEmail("abhishekpatrot30@gmail.com");
                        setAdminPassword("Abhi@1234");
                      }}
                      className="text-[11px] font-semibold text-indigo-600 dark:text-indigo-400 hover:underline flex items-center gap-1"
                    >
                      <Key className="w-3 h-3" />
                      <span>Fill 1 Main Admin credentials</span>
                    </button>

                    <div className="flex items-center gap-2">
                      <Link
                        href="/admin"
                        className="px-3 py-2 rounded-xl text-xs font-semibold text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                      >
                        Preview Admin Hub
                      </Link>

                      <button
                        type="submit"
                        disabled={isAdminAuthenticating}
                        className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 disabled:opacity-50 shadow-xs transition-all hover:scale-[1.02]"
                      >
                        {isAdminAuthenticating ? (
                          <>
                            <div className="w-3.5 h-3.5 border-2 border-white border-t-transparent rounded-full animate-spin" />
                            <span>Authenticating...</span>
                          </>
                        ) : (
                          <>
                            <Lock className="w-3.5 h-3.5" />
                            <span>Sign In as Admin</span>
                          </>
                        )}
                      </button>
                    </div>
                  </div>
                </form>
              </div>
            </div>
          )}
        </div>
      </div>

      {/* Quick Add Contact Modal */}
      <QuickAddContactModal
        isOpen={isAddContactOpen}
        onClose={() => setIsAddContactOpen(false)}
        onContactAdded={() => loadDashboardData(true)}
      />

      {/* Transcript Modal */}
      <TranscriptModal
        callLog={selectedLogForTranscript}
        onClose={() => setSelectedLogForTranscript(null)}
      />
    </div>
  );
}
