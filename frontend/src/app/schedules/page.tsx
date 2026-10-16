"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  Calendar,
  Clock,
  User,
  Sparkles,
  Mic,
  Languages,
  CheckCircle2,
  AlertCircle,
  X,
  Plus
} from "lucide-react";
import { api } from "@/lib/api";
import EmptyState from "@/components/EmptyState";

export default function SchedulesPage() {
  const [contacts, setContacts] = useState<any[]>([]);
  const [messages, setMessages] = useState<any[]>([]);
  const [schedules, setSchedules] = useState<any[]>([]);
  const [voices, setVoices] = useState<any[]>([]);

  // Form State
  const [selectedContactId, setSelectedContactId] = useState<number | "">("");
  const [selectedMessageId, setSelectedMessageId] = useState<number | "">("");
  const [scheduledDateTime, setScheduledDateTime] = useState("");
  const [language, setLanguage] = useState<"en" | "kn" | "hi">("en");
  const [voiceIdentifier, setVoiceIdentifier] = useState("alloy");

  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  useEffect(() => {
    loadData();
    // Default to tomorrow 10:00 AM
    const tomorrow = new Date();
    tomorrow.setDate(tomorrow.getDate() + 1);
    tomorrow.setHours(10, 0, 0, 0);
    setScheduledDateTime(tomorrow.toISOString().slice(0, 16));
  }, []);

  const loadData = async () => {
    try {
      const [cList, mList, sList, vList] = await Promise.all([
        api.listContacts().catch(() => []),
        api.listMessages().catch(() => []),
        api.listSchedules().catch(() => []),
        api.listVoices().catch(() => [])
      ]);
      setContacts(cList);
      setMessages(mList);
      setSchedules(sList);
      setVoices(vList);
      if (cList.length > 0 && !selectedContactId) setSelectedContactId(cList[0].id);
      if (mList.length > 0 && !selectedMessageId) setSelectedMessageId(mList[0].id);
    } catch (e) {
      console.error(e);
    } finally {
      setIsLoading(false);
    }
  };

  const handleScheduleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectedContactId) {
      setStatusMessage({ type: "error", text: "Please select a contact recipient." });
      return;
    }
    if (!scheduledDateTime) {
      setStatusMessage({ type: "error", text: "Please select a valid scheduled date and time." });
      return;
    }

    setIsSubmitting(true);
    setStatusMessage(null);

    try {
      const utcTime = new Date(scheduledDateTime).toISOString();
      await api.scheduleCall({
        contact_id: Number(selectedContactId),
        message_id: selectedMessageId ? Number(selectedMessageId) : null,
        scheduled_time: utcTime,
        timezone: "Asia/Kolkata",
        language: language,
        voice_identifier: voiceIdentifier
      });

      setStatusMessage({
        type: "success",
        text: "Call successfully scheduled and enqueued for dispatch!"
      });
      loadData();
    } catch (e: any) {
      setStatusMessage({
        type: "error",
        text: e.message || "Failed to schedule call."
      });
    } finally {
      setIsSubmitting(false);
    }
  };

  const cancelCall = async (id: number) => {
    if (!confirm("Are you sure you want to cancel this scheduled call?")) return;
    try {
      await api.cancelSchedule(id);
      loadData();
    } catch (e: any) {
      alert(e.message || "Failed to cancel call");
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
          <Calendar className="w-7 h-7 text-brand-500" />
          Call Scheduling
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          Durable background telephony scheduling with contact verification, timezone accuracy, and duplicate protection.
        </p>
      </div>

      {statusMessage && (
        <div
          className={`p-3.5 rounded-xl text-xs flex items-center gap-2.5 ${
            statusMessage.type === "success"
              ? "bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300"
              : "bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300"
          }`}
        >
          {statusMessage.type === "success" ? <CheckCircle2 className="w-4 h-4 flex-shrink-0" /> : <AlertCircle className="w-4 h-4 flex-shrink-0" />}
          <span>{statusMessage.text}</span>
        </div>
      )}

      {/* Schedule Form */}
      <div className="glass-card p-6">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white pb-3 border-b border-slate-200 dark:border-slate-800 mb-5">
          Schedule a New Outbound Call
        </h3>

        <form onSubmit={handleScheduleSubmit} className="space-y-4">
          <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
            {/* Contact Recipient */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Select Contact Recipient
                </label>
                <Link href="/contacts" className="text-[11px] font-semibold text-brand-600 hover:underline flex items-center gap-1">
                  <Plus className="w-3 h-3" /> Add Contact
                </Link>
              </div>
              {contacts.length === 0 ? (
                <div className="p-3 rounded-xl border border-dashed border-amber-300 dark:border-amber-800 bg-amber-50/50 dark:bg-amber-950/30 text-xs text-amber-800 dark:text-amber-300">
                  No contacts found in your address book.{" "}
                  <Link href="/contacts" className="font-bold underline">
                    Add a contact first
                  </Link>
                </div>
              ) : (
                <select
                  required
                  value={selectedContactId}
                  onChange={(e) => setSelectedContactId(Number(e.target.value))}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium"
                >
                  {contacts.map((c) => (
                    <option key={c.id} value={c.id}>
                      {c.name} ({c.phone}) — {c.relationship_type}
                    </option>
                  ))}
                </select>
              )}
            </div>

            {/* Message Template */}
            <div>
              <div className="flex items-center justify-between mb-1">
                <label className="text-xs font-semibold text-slate-700 dark:text-slate-300">
                  Message Script
                </label>
                <Link href="/composer" className="text-[11px] font-semibold text-brand-600 hover:underline flex items-center gap-1">
                  <Sparkles className="w-3 h-3" /> Compose New
                </Link>
              </div>
              {messages.length === 0 ? (
                <div className="p-3 rounded-xl border border-dashed border-slate-300 dark:border-slate-700 text-xs text-slate-500">
                  No templates saved. A default spoken greeting will be used, or{" "}
                  <Link href="/composer" className="font-bold text-brand-600 underline">
                    write one in Kannada/Hindi/English
                  </Link>
                  .
                </div>
              ) : (
                <select
                  value={selectedMessageId}
                  onChange={(e) => setSelectedMessageId(Number(e.target.value))}
                  className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium"
                >
                  <option value="">Default Friendly Reminder</option>
                  {messages.map((m) => (
                    <option key={m.id} value={m.id}>
                      {m.title} ({m.language.toUpperCase()})
                    </option>
                  ))}
                </select>
              )}
            </div>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-3 gap-4 pt-2">
            {/* Date and Time */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Scheduled Date & Time (IST)
              </label>
              <input
                type="datetime-local"
                required
                value={scheduledDateTime}
                onChange={(e) => setScheduledDateTime(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
              />
            </div>

            {/* Language */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Call Spoken Language
              </label>
              <select
                value={language}
                onChange={(e) => setLanguage(e.target.value as any)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
              >
                <option value="en">English (Indian Accent)</option>
                <option value="kn">ಕನ್ನಡ (Kannada)</option>
                <option value="hi">हिंदी (Hindi)</option>
              </select>
            </div>

            {/* Voice */}
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Voice Selection
              </label>
              <select
                value={voiceIdentifier}
                onChange={(e) => setVoiceIdentifier(e.target.value)}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
              >
                <option value="alloy">Alloy (Balanced)</option>
                <option value="echo">Echo (Authoritative)</option>
                <option value="shimmer">Shimmer (Warm/Friendly)</option>
                <option value="kannada_female">Kavya (Kannada Native)</option>
                <option value="hindi_male">Aarav (Hindi Native)</option>
              </select>
            </div>
          </div>

          <div className="pt-3">
            <button
              type="submit"
              disabled={isSubmitting || contacts.length === 0}
              className="px-6 py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow disabled:opacity-50 transition-all flex items-center gap-2"
            >
              <Calendar className="w-4 h-4" />
              {isSubmitting ? "Enqueuing Call..." : "Confirm & Schedule Call"}
            </button>
          </div>
        </form>
      </div>

      {/* Scheduled Calls List */}
      <div className="glass-card p-6 space-y-4">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white">
          All Scheduled Calls ({schedules.length})
        </h3>

        {schedules.length === 0 ? (
          <EmptyState
            icon={Calendar}
            title="No calls currently scheduled"
            description="Use the scheduling form above to schedule your first automated call."
          />
        ) : (
          <div className="space-y-3">
            {schedules.map((item) => (
              <div
                key={item.id}
                className="p-4 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
              >
                <div className="space-y-1">
                  <div className="flex items-center gap-2">
                    <p className="text-xs font-bold text-slate-900 dark:text-white">
                      {item.contact?.name || "Recipient"} ({item.contact?.phone})
                    </p>
                    <span className="text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
                      {item.language} • {item.voice_identifier}
                    </span>
                  </div>
                  <p className="text-xs text-slate-500 flex items-center gap-1.5">
                    <Clock className="w-3.5 h-3.5 text-brand-500" />
                    Scheduled: {new Date(item.scheduled_time).toLocaleString("en-IN", { timeZone: "Asia/Kolkata" })}
                  </p>
                  {item.message && (
                    <p className="text-[11px] text-slate-600 dark:text-slate-400 italic line-clamp-1">
                      &quot;{item.message.content}&quot;
                    </p>
                  )}
                </div>

                <div className="flex items-center gap-2 self-end sm:self-center">
                  <span
                    className={`text-[10px] font-bold px-2 py-0.5 rounded-full ${
                      item.status === "SCHEDULED"
                        ? "bg-blue-100 text-blue-700 dark:bg-blue-950 dark:text-blue-300 border border-blue-200 dark:border-blue-900"
                        : item.status === "CANCELLED"
                        ? "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-400"
                        : "bg-emerald-100 text-emerald-700"
                    }`}
                  >
                    {item.status}
                  </span>
                  {item.status === "SCHEDULED" && (
                    <button
                      onClick={() => cancelCall(item.id)}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 border border-rose-200 dark:border-rose-900/50"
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
  );
}
