"use client";

import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import {
  Brain,
  ShieldCheck,
  Plus,
  Trash2,
  Search,
  CheckCircle2,
  AlertCircle,
  Edit3,
  Save,
  X,
  Sliders,
  Globe,
  Mic,
  Bell,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  MemoryCategory,
  SupportedLanguage,
  UserMemoryItem,
  UserPreferencesSummary,
} from "@/types/callmate";

const CATEGORY_LABELS: Record<MemoryCategory, string> = {
  preference: "Preference",
  contact_note: "Contact Note",
  routine: "Routine",
  instruction: "Instruction",
};

export default function MemoryManager() {
  const [memories, setMemories] = useState<UserMemoryItem[]>([]);
  const [preferences, setPreferences] = useState<UserPreferencesSummary | null>(null);
  const [privacyNote, setPrivacyNote] = useState<string>(
    "Private call transcripts are never stored automatically into AI memory."
  );

  const [categoryFilter, setCategoryFilter] = useState<string>("ALL");
  const [searchQuery, setSearchQuery] = useState("");
  const [isLoading, setIsLoading] = useState(true);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(
    null
  );

  // Add Memory Form
  const [showAddForm, setShowAddForm] = useState(false);
  const [newCategory, setNewCategory] = useState<MemoryCategory>("preference");
  const [newTitle, setNewTitle] = useState("");
  const [newContent, setNewContent] = useState("");
  const [newLanguage, setNewLanguage] = useState<SupportedLanguage>("en");
  const [explicitConfirm, setExplicitConfirm] = useState(false);
  const [isSaving, setIsSaving] = useState(false);

  // Edit inline state
  const [editingId, setEditingId] = useState<number | null>(null);
  const [editTitle, setEditTitle] = useState("");
  const [editContent, setEditContent] = useState("");

  const loadMemories = useCallback(async () => {
    setIsLoading(true);
    try {
      const res = await api.listMemories(categoryFilter, searchQuery.trim() || undefined);
      setMemories(res.memories || []);
      setPreferences(res.preferences || null);
      if (res.privacy_policy_note) setPrivacyNote(res.privacy_policy_note);
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to load AI memories." });
    } finally {
      setIsLoading(false);
    }
  }, [categoryFilter, searchQuery]);

  useEffect(() => {
    loadMemories();
  }, [loadMemories]);

  const handleCreateMemory = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!newTitle.trim() || !newContent.trim()) {
      setStatusMessage({ type: "error", text: "Please provide both title and memory content." });
      return;
    }
    if (!explicitConfirm) {
      setStatusMessage({
        type: "error",
        text: "Please check the confirmation box before saving to Personal AI Memory.",
      });
      return;
    }

    setIsSaving(true);
    setStatusMessage(null);
    try {
      await api.createMemory({
        category: newCategory,
        title: newTitle.trim(),
        content: newContent.trim(),
        language: newLanguage,
        source: "manual",
        explicit_confirmation: true,
      });
      setNewTitle("");
      setNewContent("");
      setExplicitConfirm(false);
      setShowAddForm(false);
      setStatusMessage({ type: "success", text: "Approved memory saved." });
      await loadMemories();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to save memory." });
    } finally {
      setIsSaving(false);
    }
  };

  const handleDeleteMemory = async (id: number, title: string) => {
    if (!confirm(`Delete approved memory "${title}"?`)) return;
    setStatusMessage(null);
    try {
      await api.deleteMemory(id);
      setStatusMessage({ type: "success", text: `Deleted memory "${title}".` });
      await loadMemories();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to delete memory." });
    }
  };

  const handleClearAll = async () => {
    if (!confirm("Delete ALL approved memories? Your call history and contacts will remain untouched.")) return;
    setStatusMessage(null);
    try {
      const res = await api.clearAllMemories();
      setStatusMessage({
        type: "success",
        text: res.message || `Cleared ${res.deleted_count} memories.`,
      });
      await loadMemories();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to clear memories." });
    }
  };

  const startEditing = (item: UserMemoryItem) => {
    setEditingId(item.id);
    setEditTitle(item.title);
    setEditContent(item.content);
  };

  const handleSaveEdit = async (id: number) => {
    if (!editTitle.trim() || !editContent.trim()) return;
    setStatusMessage(null);
    try {
      await api.updateMemory(id, {
        title: editTitle.trim(),
        content: editContent.trim(),
      });
      setEditingId(null);
      setStatusMessage({ type: "success", text: "Memory updated." });
      await loadMemories();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to update memory." });
    }
  };

  const parsedNotif = React.useMemo(() => {
    if (!preferences?.notification_preferences) return { email: true, sms: false, in_app: true };
    try {
      return JSON.parse(preferences.notification_preferences);
    } catch {
      return { email: true, sms: false, in_app: true };
    }
  }, [preferences]);

  return (
    <div className="space-y-6">
      {/* Privacy Policy Guarantee Banner */}
      <div className="p-4 rounded-2xl bg-emerald-50/90 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/70 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
        <div className="flex items-start gap-3">
          <ShieldCheck className="w-5 h-5 text-emerald-600 dark:text-emerald-400 shrink-0 mt-0.5" />
          <div className="space-y-0.5">
            <h2 className="text-xs sm:text-sm font-extrabold text-emerald-950 dark:text-emerald-200">
              Zero-Auto-Transcript Privacy Guarantee
            </h2>
            <p className="text-xs text-emerald-800 dark:text-emerald-300">{privacyNote}</p>
          </div>
        </div>
        <span className="inline-flex items-center gap-1.5 px-3 py-1 rounded-full text-[11px] font-bold bg-white dark:bg-slate-900 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-700 shrink-0 self-start sm:self-center">
          Auto Transcript Memory: {preferences?.auto_store_transcripts ? "ON" : "OFF"}
        </span>
      </div>

      {/* User Preferences Summary */}
      {preferences && (
        <section
          aria-label="User Preferences"
          className="glass-card p-5 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 space-y-4"
        >
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex items-center gap-2">
              <Sliders className="w-4 h-4 text-brand-500" />
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                Active Assistant &amp; Call Preferences
              </h3>
            </div>
            <Link
              href="/profile"
              className="text-xs font-semibold text-brand-600 dark:text-brand-400 hover:underline"
            >
              Edit in Profile &amp; Settings
            </Link>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-3 text-xs">
            <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-800">
              <p className="text-[11px] text-slate-500 flex items-center gap-1.5">
                <Globe className="w-3.5 h-3.5 text-brand-500" />
                Preferred Language
              </p>
              <p className="font-bold text-slate-900 dark:text-white mt-1 uppercase">
                {preferences.preferred_language === "kn"
                  ? "ಕನ್ನಡ (KN)"
                  : preferences.preferred_language === "hi"
                  ? "हिंदी (HI)"
                  : "English (EN)"}
              </p>
            </div>

            <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-800">
              <p className="text-[11px] text-slate-500 flex items-center gap-1.5">
                <Mic className="w-3.5 h-3.5 text-indigo-500" />
                Preferred Voice
              </p>
              <p className="font-bold text-slate-900 dark:text-white mt-1 capitalize">
                {preferences.preferred_voice}
              </p>
            </div>

            <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-800">
              <p className="text-[11px] text-slate-500">Timezone</p>
              <p className="font-bold text-slate-900 dark:text-white mt-1">{preferences.timezone}</p>
            </div>

            <div className="p-3 rounded-2xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200/80 dark:border-slate-800">
              <p className="text-[11px] text-slate-500 flex items-center gap-1.5">
                <Bell className="w-3.5 h-3.5 text-emerald-500" />
                Notification Channels
              </p>
              <p className="font-bold text-slate-900 dark:text-white mt-1">
                {[
                  parsedNotif.email ? "Email" : null,
                  parsedNotif.sms ? "SMS" : null,
                  parsedNotif.in_app ? "In-App" : null,
                ]
                  .filter(Boolean)
                  .join(" • ") || "None"}
              </p>
            </div>
          </div>
        </section>
      )}

      {statusMessage && (
        <div
          role="status"
          className={`p-3.5 rounded-xl text-xs flex items-center gap-2.5 ${
            statusMessage.type === "success"
              ? "bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-800"
              : "bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-800"
          }`}
        >
          {statusMessage.type === "success" ? (
            <CheckCircle2 className="w-4 h-4 shrink-0" />
          ) : (
            <AlertCircle className="w-4 h-4 shrink-0" />
          )}
          <span>{statusMessage.text}</span>
        </div>
      )}

      {/* Approved Memories Management Section */}
      <section
        aria-label="Approved AI Memories"
        className="glass-card p-6 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 space-y-5"
      >
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center">
              <Brain className="w-5 h-5" />
            </div>
            <div>
              <h3 className="text-sm font-extrabold text-slate-900 dark:text-white">
                Approved Personal Memories ({memories.length})
              </h3>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Review, edit, or delete facts you explicitly asked CallMate AI to remember
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            {memories.length > 0 && (
              <button
                type="button"
                onClick={handleClearAll}
                className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold text-rose-600 dark:text-rose-400 border border-rose-200 dark:border-rose-900/60 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors"
              >
                <Trash2 className="w-3.5 h-3.5" />
                <span>Clear All</span>
              </button>
            )}
            <button
              type="button"
              onClick={() => setShowAddForm(!showAddForm)}
              className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all"
            >
              <Plus className="w-4 h-4" />
              <span>{showAddForm ? "Close Form" : "Add Memory"}</span>
            </button>
          </div>
        </div>

        {/* Add Memory Form */}
        {showAddForm && (
          <form
            onSubmit={handleCreateMemory}
            className="p-4 rounded-2xl bg-slate-50 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 space-y-3"
          >
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
              <div>
                <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Category
                </label>
                <select
                  value={newCategory}
                  onChange={(e) => setNewCategory(e.target.value as MemoryCategory)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs outline-none"
                >
                  <option value="preference">Preference</option>
                  <option value="contact_note">Contact Note</option>
                  <option value="routine">Routine</option>
                  <option value="instruction">Instruction</option>
                </select>
              </div>
              <div>
                <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                  Language
                </label>
                <select
                  value={newLanguage}
                  onChange={(e) => setNewLanguage(e.target.value as SupportedLanguage)}
                  className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs outline-none"
                >
                  <option value="en">English</option>
                  <option value="hi">हिंदी (Hindi)</option>
                  <option value="kn">ಕನ್ನಡ (Kannada)</option>
                </select>
              </div>
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Memory Title
              </label>
              <input
                type="text"
                required
                value={newTitle}
                onChange={(e) => setNewTitle(e.target.value)}
                placeholder="e.g. Preferred Calling Hours"
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>

            <div>
              <label className="block text-[11px] font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Memory Details
              </label>
              <textarea
                rows={3}
                required
                value={newContent}
                onChange={(e) => setNewContent(e.target.value)}
                placeholder="e.g. Please schedule personal reminder calls only between 10 AM and 7 PM IST."
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>

            <label className="flex items-start gap-2.5 text-xs text-slate-700 dark:text-slate-300 cursor-pointer">
              <input
                type="checkbox"
                checked={explicitConfirm}
                onChange={(e) => setExplicitConfirm(e.target.checked)}
                className="mt-0.5 rounded text-brand-600 focus:ring-brand-500"
              />
              <span>
                I explicitly approve storing this memory for my CallMate AI assistant (never private call transcripts).
              </span>
            </label>

            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setShowAddForm(false)}
                className="px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-600 dark:text-slate-300 hover:bg-slate-200/70 dark:hover:bg-slate-800"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={isSaving || !explicitConfirm}
                className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-bold text-white bg-brand-600 hover:bg-brand-500 disabled:opacity-50"
              >
                <Save className="w-3.5 h-3.5" />
                <span>{isSaving ? "Saving..." : "Confirm & Save Memory"}</span>
              </button>
            </div>
          </form>
        )}

        {/* Filter & Search Bar */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-1.5">
            {(
              [
                { id: "ALL", label: "All" },
                { id: "preference", label: "Preferences" },
                { id: "contact_note", label: "Contact Notes" },
                { id: "routine", label: "Routines" },
                { id: "instruction", label: "Instructions" },
              ] as const
            ).map((cat) => (
              <button
                key={cat.id}
                type="button"
                onClick={() => setCategoryFilter(cat.id)}
                className={`px-3 py-1.5 rounded-xl text-xs font-bold transition-colors ${
                  categoryFilter === cat.id
                    ? "bg-brand-600 text-white"
                    : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700"
                }`}
              >
                {cat.label}
              </button>
            ))}
          </div>

          <div className="relative sm:w-64">
            <Search className="w-3.5 h-3.5 text-slate-400 absolute left-3 top-2.5" />
            <input
              type="text"
              aria-label="Search memories"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              placeholder="Search approved memories..."
              className="w-full pl-8 pr-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>
        </div>

        {/* Memory Cards */}
        {isLoading ? (
          <div className="space-y-3 py-4">
            <div className="h-20 rounded-2xl bg-slate-100 dark:bg-slate-800 animate-pulse" />
            <div className="h-20 rounded-2xl bg-slate-100 dark:bg-slate-800 animate-pulse" />
          </div>
        ) : memories.length === 0 ? (
          <div className="py-12 text-center space-y-2 border border-dashed border-slate-200 dark:border-slate-800 rounded-2xl">
            <Brain className="w-8 h-8 text-slate-300 dark:text-slate-600 mx-auto" />
            <p className="text-sm font-bold text-slate-800 dark:text-slate-200">No approved memories stored</p>
            <p className="text-xs text-slate-500 max-w-md mx-auto">
              Add a preference manually above, or ask the AI Assistant to remember a preference and confirm it.
            </p>
          </div>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3.5">
            {memories.map((mem) => {
              const isEditing = editingId === mem.id;
              return (
                <article
                  key={mem.id}
                  className="p-4 rounded-2xl border border-slate-200/80 dark:border-slate-800 bg-white/60 dark:bg-slate-900/50 space-y-2.5"
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex flex-wrap items-center gap-1.5">
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-indigo-50 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300 border border-indigo-200/70 dark:border-indigo-800">
                        {CATEGORY_LABELS[mem.category as MemoryCategory] || mem.category}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-bold uppercase bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {mem.language}
                      </span>
                      <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-emerald-50 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300">
                        {mem.source === "assistant_confirmed" ? "Assistant Approved" : "Manual"}
                      </span>
                    </div>

                    <div className="flex items-center gap-1 shrink-0">
                      {!isEditing ? (
                        <>
                          <button
                            type="button"
                            onClick={() => startEditing(mem)}
                            aria-label={`Edit ${mem.title}`}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-brand-600 hover:bg-slate-100 dark:hover:bg-slate-800"
                          >
                            <Edit3 className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => handleDeleteMemory(mem.id, mem.title)}
                            aria-label={`Delete ${mem.title}`}
                            className="p-1.5 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </>
                      ) : (
                        <>
                          <button
                            type="button"
                            onClick={() => handleSaveEdit(mem.id)}
                            aria-label="Save changes"
                            className="p-1.5 rounded-lg text-emerald-600 hover:bg-emerald-50 dark:hover:bg-emerald-950/40"
                          >
                            <Save className="w-3.5 h-3.5" />
                          </button>
                          <button
                            type="button"
                            onClick={() => setEditingId(null)}
                            aria-label="Cancel editing"
                            className="p-1.5 rounded-lg text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800"
                          >
                            <X className="w-3.5 h-3.5" />
                          </button>
                        </>
                      )}
                    </div>
                  </div>

                  {isEditing ? (
                    <div className="space-y-2">
                      <input
                        type="text"
                        value={editTitle}
                        onChange={(e) => setEditTitle(e.target.value)}
                        className="w-full px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs font-bold"
                      />
                      <textarea
                        rows={2}
                        value={editContent}
                        onChange={(e) => setEditContent(e.target.value)}
                        className="w-full px-3 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs"
                      />
                    </div>
                  ) : (
                    <>
                      <h4 className="text-xs sm:text-sm font-bold text-slate-900 dark:text-white">
                        {mem.title}
                      </h4>
                      <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
                        {mem.content}
                      </p>
                    </>
                  )}

                  <p className="text-[10px] text-slate-400">
                    Updated{" "}
                    {new Date(mem.updated_at).toLocaleString("en-IN", {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      minute: "2-digit",
                    })}
                  </p>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
