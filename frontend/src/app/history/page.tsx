"use client";

import React, { useState, useEffect } from "react";
import {
  History,
  Phone,
  Search,
  Filter,
  FileText,
  Clock,
  RotateCcw,
  CheckCircle2,
  AlertTriangle,
  Calendar
} from "lucide-react";
import { api } from "@/lib/api";
import EmptyState from "@/components/EmptyState";
import TranscriptModal from "@/components/TranscriptModal";

export default function HistoryPage() {
  const [logs, setLogs] = useState<any[]>([]);
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("ALL");
  const [isLoading, setIsLoading] = useState(true);
  const [selectedLogForTranscript, setSelectedLogForTranscript] = useState<any | null>(null);

  useEffect(() => {
    loadHistory();
  }, [statusFilter]);

  const loadHistory = async () => {
    setIsLoading(true);
    try {
      const data = await api.listCallHistory({
        status: statusFilter === "ALL" ? undefined : statusFilter,
        search: search.trim() || undefined,
        limit: 50
      });
      setLogs(data);
    } catch (e) {
      console.error(e);
    } finally {
      setIsLoading(false);
    }
  };

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    loadHistory();
  };

  const retryCall = async (logId: number) => {
    try {
      await api.retryCall(logId);
      alert("Call schedule successfully recreated for retry!");
      loadHistory();
    } catch (e: any) {
      alert(e.message || "Failed to retry call");
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
          <History className="w-7 h-7 text-brand-500" />
          Call History & Transcripts
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          Historical record of outbound calls, audio transcripts, executive summaries, and action items.
        </p>
      </div>

      {/* Filter and Search Bar */}
      <div className="glass-card p-4 flex flex-col sm:flex-row items-center justify-between gap-3">
        <form onSubmit={handleSearchSubmit} className="relative w-full sm:w-72">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-2.5" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search by phone number..."
            className="w-full pl-9 pr-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
          />
        </form>

        <div className="flex items-center gap-2 w-full sm:w-auto">
          <span className="text-xs text-slate-500 font-medium">Status:</span>
          <select
            value={statusFilter}
            onChange={(e) => setStatusFilter(e.target.value)}
            className="px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium"
          >
            <option value="ALL">All Statuses</option>
            <option value="COMPLETED">Completed</option>
            <option value="FAILED">Failed</option>
          </select>
        </div>
      </div>

      {/* History Records List */}
      <div className="glass-card p-6 space-y-4">
        {isLoading ? (
          <div className="py-12 text-center text-xs text-slate-500">Loading call history...</div>
        ) : logs.length === 0 ? (
          <EmptyState
            icon={History}
            title="No call records found"
            description="Calls dispatched by the background worker will be recorded here with duration and transcripts."
            actionText="Schedule New Call"
            actionHref="/schedules"
          />
        ) : (
          <div className="space-y-3">
            {logs.map((log) => (
              <div
                key={log.id}
                className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 hover:border-slate-300 transition-colors"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2.5">
                    <p className="text-xs font-bold text-slate-900 dark:text-white">
                      {log.contact?.name || log.recipient_phone}
                    </p>
                    <span
                      className={`text-[9px] font-bold px-2 py-0.5 rounded-full ${
                        log.status === "COMPLETED"
                          ? "bg-emerald-100 text-emerald-800 dark:bg-emerald-950 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800"
                          : "bg-rose-100 text-rose-800 dark:bg-rose-950 dark:text-rose-300 border border-rose-200 dark:border-rose-800"
                      }`}
                    >
                      {log.status}
                    </span>
                    <span className="text-[10px] text-slate-400">
                      via {log.telephony_provider}
                    </span>
                  </div>

                  <p className="text-[11px] text-slate-500 flex items-center gap-2">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3 text-brand-500" /> Duration: {log.duration_seconds}s
                    </span>
                    <span>•</span>
                    <span>{new Date(log.created_at).toLocaleString("en-IN")}</span>
                  </p>

                  {log.summary && (
                    <p className="text-xs text-slate-600 dark:text-slate-300 pt-1 line-clamp-1 italic">
                      &quot;{log.summary}&quot;
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center">
                  {log.transcript && (
                    <button
                      onClick={() => setSelectedLogForTranscript(log)}
                      className="flex items-center gap-1.5 px-3 py-1.5 rounded-xl text-xs font-semibold text-brand-600 dark:text-brand-400 bg-brand-50 dark:bg-brand-950/60 hover:bg-brand-100 transition-colors border border-brand-100 dark:border-brand-900/40"
                    >
                      <FileText className="w-3.5 h-3.5" />
                      View Transcript
                    </button>
                  )}

                  {log.status === "FAILED" && (
                    <button
                      onClick={() => retryCall(log.id)}
                      className="flex items-center gap-1 px-3 py-1.5 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                    >
                      <RotateCcw className="w-3.5 h-3.5 text-amber-500" />
                      Retry Call
                    </button>
                  )}
                </div>
              </div>
            ))}
          </div>
        )}
      </div>

      {/* Transcript Modal */}
      <TranscriptModal
        callLog={selectedLogForTranscript}
        onClose={() => setSelectedLogForTranscript(null)}
      />
    </div>
  );
}
