"use client";

import React, { useState, useEffect } from "react";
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
  RotateCcw
} from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import { api } from "@/lib/api";
import StatCard from "@/components/StatCard";
import EmptyState from "@/components/EmptyState";
import TranscriptModal from "@/components/TranscriptModal";

export default function DashboardPage() {
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  const [metrics, setMetrics] = useState({
    total_calls: 0,
    completed_calls: 0,
    failed_calls: 0,
    scheduled_pending: 0,
    success_rate_percent: 0.0,
    total_duration_minutes: 0.0
  });
  const [upcomingSchedules, setUpcomingSchedules] = useState<any[]>([]);
  const [recentLogs, setRecentLogs] = useState<any[]>([]);
  const [isLoading, setIsLoading] = useState(true);
  const [selectedLogForTranscript, setSelectedLogForTranscript] = useState<any | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
      return;
    }

    if (user) {
      loadDashboardData();
    }
  }, [user, authLoading]);

  const loadDashboardData = async () => {
    setIsLoading(true);
    try {
      const [m, s, h] = await Promise.all([
        api.getCallMetrics().catch(() => ({ total_calls: 0, completed_calls: 0, failed_calls: 0, scheduled_pending: 0, success_rate_percent: 0, total_duration_minutes: 0 })),
        api.listSchedules().catch(() => []),
        api.listCallHistory({ limit: 5 }).catch(() => [])
      ]);

      setMetrics(m);
      setUpcomingSchedules(s.filter((item: any) => item.status === "SCHEDULED" || item.status === "INITIATING").slice(0, 5));
      setRecentLogs(h);
    } catch (e) {
      console.error("Dashboard data load error", e);
    } finally {
      setIsLoading(false);
    }
  };

  const cancelCall = async (id: number) => {
    try {
      await api.cancelSchedule(id);
      loadDashboardData();
    } catch (e: any) {
      alert(e.message || "Failed to cancel call");
    }
  };

  if (authLoading || isLoading) {
    return (
      <div className="py-20 text-center space-y-3">
        <div className="w-10 h-10 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-semibold tracking-wide">Loading workspace...</p>
      </div>
    );
  }

  const langNames: Record<string, string> = {
    en: "English",
    kn: "ಕನ್ನಡ (Kannada)",
    hi: "हिंदी (Hindi)"
  };

  return (
    <div className="space-y-8">
      {/* Header Greeting */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-2">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
              Namaste, {user?.full_name?.split(" ")[0] || "User"}
            </h1>
            <span className="text-[10px] font-bold uppercase tracking-wider px-2 py-0.5 rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300 border border-brand-200 dark:border-brand-800">
              {langNames[user?.preferred_language || "en"]}
            </span>
          </div>
          <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
            Personal Call Assistant active • Timezone: {user?.timezone || "Asia/Kolkata"}
          </p>
        </div>

        <div className="flex items-center gap-2">
          <Link
            href="/composer"
            className="flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all"
          >
            <Sparkles className="w-3.5 h-3.5" />
            Write AI Message
          </Link>
          <Link
            href="/schedules"
            className="flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 glass hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            <Calendar className="w-3.5 h-3.5" />
            Schedule Call
          </Link>
        </div>
      </div>

      {/* Metrics Row (Dynamically calculated from real database) */}
      <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
        <StatCard
          title="Total Outbound Calls"
          value={metrics.total_calls}
          subtitle={`${metrics.total_duration_minutes} min total duration`}
          icon={PhoneCall}
          color="indigo"
        />
        <StatCard
          title="Completed Calls"
          value={metrics.completed_calls}
          subtitle="Successfully delivered"
          icon={CheckCircle2}
          color="emerald"
        />
        <StatCard
          title="Pending Scheduled"
          value={metrics.scheduled_pending}
          subtitle="Enqueued for dispatch"
          icon={Clock}
          color="blue"
        />
        <StatCard
          title="Delivery Success Rate"
          value={`${metrics.success_rate_percent}%`}
          subtitle={`${metrics.failed_calls} attempts failed`}
          icon={TrendingUp}
          color="amber"
        />
      </div>

      {/* Quick Action Shortcuts */}
      <div className="grid grid-cols-2 sm:grid-cols-4 gap-3">
        <Link
          href="/composer"
          className="glass-card p-4 flex items-center gap-3 group hover:border-brand-400 transition-all"
        >
          <div className="w-10 h-10 rounded-xl bg-purple-50 dark:bg-purple-950/40 text-purple-600 flex items-center justify-center transition-transform group-hover:scale-105">
            <Sparkles className="w-5 h-5" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900 dark:text-white">AI Composer</p>
            <p className="text-[10px] text-slate-500">Kannada, Hindi, English</p>
          </div>
        </Link>

        <Link
          href="/voices"
          className="glass-card p-4 flex items-center gap-3 group hover:border-brand-400 transition-all"
        >
          <div className="w-10 h-10 rounded-xl bg-rose-50 dark:bg-rose-950/40 text-rose-600 flex items-center justify-center transition-transform group-hover:scale-105">
            <Mic className="w-5 h-5" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900 dark:text-white">Voice Studio</p>
            <p className="text-[10px] text-slate-500">Record or choose AI</p>
          </div>
        </Link>

        <Link
          href="/schedules"
          className="glass-card p-4 flex items-center gap-3 group hover:border-brand-400 transition-all"
        >
          <div className="w-10 h-10 rounded-xl bg-blue-50 dark:bg-blue-950/40 text-blue-600 flex items-center justify-center transition-transform group-hover:scale-105">
            <Calendar className="w-5 h-5" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900 dark:text-white">Schedule Call</p>
            <p className="text-[10px] text-slate-500">Pick date & time</p>
          </div>
        </Link>

        <Link
          href="/contacts"
          className="glass-card p-4 flex items-center gap-3 group hover:border-brand-400 transition-all"
        >
          <div className="w-10 h-10 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 flex items-center justify-center transition-transform group-hover:scale-105">
            <Users className="w-5 h-5" />
          </div>
          <div>
            <p className="text-xs font-bold text-slate-900 dark:text-white">Contacts</p>
            <p className="text-[10px] text-slate-500">+91 Normalization</p>
          </div>
        </Link>
      </div>

      {/* Main Content Two Columns */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Upcoming Scheduled Calls */}
        <div className="glass-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Calendar className="w-4 h-4 text-brand-500" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Upcoming Scheduled Calls
              </h3>
            </div>
            <Link href="/schedules" className="text-xs font-semibold text-brand-600 hover:underline">
              View all
            </Link>
          </div>

          {upcomingSchedules.length === 0 ? (
            <EmptyState
              icon={Calendar}
              title="No upcoming calls scheduled"
              description="Schedule a polite reminder, greeting, or business follow-up call."
              actionText="Schedule a Call"
              actionHref="/schedules"
            />
          ) : (
            <div className="space-y-2.5">
              {upcomingSchedules.map((item) => (
                <div
                  key={item.id}
                  className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex items-center justify-between gap-3"
                >
                  <div className="space-y-0.5">
                    <p className="text-xs font-bold text-slate-900 dark:text-white">
                      {item.contact?.name || "Contact"} ({item.contact?.phone})
                    </p>
                    <p className="text-[11px] text-slate-500 flex items-center gap-1.5">
                      <Clock className="w-3 h-3 text-brand-500" />
                      {new Date(item.scheduled_time).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="text-[10px] font-bold px-2 py-0.5 rounded-full bg-blue-100 dark:bg-blue-950 text-blue-700 dark:text-blue-300 border border-blue-200 dark:border-blue-900">
                      {item.status}
                    </span>
                    <button
                      onClick={() => cancelCall(item.id)}
                      className="text-[11px] font-semibold text-rose-500 hover:text-rose-700"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>

        {/* Recent Call Activity */}
        <div className="glass-card p-6 space-y-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-2">
              <PhoneCall className="w-4 h-4 text-emerald-500" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Recent Call Activity
              </h3>
            </div>
            <Link href="/history" className="text-xs font-semibold text-brand-600 hover:underline">
              Full history
            </Link>
          </div>

          {recentLogs.length === 0 ? (
            <EmptyState
              icon={PhoneCall}
              title="No recent calls completed"
              description="Once calls are dispatched by the telephony worker, genuine logs and transcripts will appear here."
              actionText="Write First Message"
              actionHref="/composer"
            />
          ) : (
            <div className="space-y-2.5">
              {recentLogs.map((log) => (
                <div
                  key={log.id}
                  className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex items-center justify-between gap-3"
                >
                  <div>
                    <div className="flex items-center gap-2">
                      <p className="text-xs font-bold text-slate-900 dark:text-white">
                        {log.contact?.name || log.recipient_phone}
                      </p>
                      <span
                        className={`text-[9px] font-bold px-1.5 py-0.5 rounded-md ${
                          log.status === "COMPLETED"
                            ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                            : "bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                        }`}
                      >
                        {log.status}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 mt-0.5">
                      Duration: {log.duration_seconds}s • {new Date(log.created_at).toLocaleDateString("en-IN")}
                    </p>
                  </div>
                  {log.transcript && (
                    <button
                      onClick={() => setSelectedLogForTranscript(log)}
                      className="flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold text-brand-600 dark:text-brand-400 bg-brand-50 dark:bg-brand-950/60 hover:bg-brand-100 transition-colors"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      Transcript
                    </button>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Transcript Modal */}
      <TranscriptModal
        callLog={selectedLogForTranscript}
        onClose={() => setSelectedLogForTranscript(null)}
      />
    </div>
  );
}
