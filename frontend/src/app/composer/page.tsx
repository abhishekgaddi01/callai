"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import {
  Sparkles,
  Languages,
  CheckCircle2,
  Clock,
  ArrowRight,
  BookOpen,
  Send,
  Save,
  Check,
  AlertCircle,
  Copy
} from "lucide-react";
import { api } from "@/lib/api";

export default function ComposerPage() {
  const [prompt, setPrompt] = useState("");
  const [targetLanguage, setTargetLanguage] = useState<"en" | "kn" | "hi">("en");
  const [tone, setTone] = useState<"polite" | "formal" | "friendly" | "urgent">("polite");
  const [recipientName, setRecipientName] = useState("");
  const [contacts, setContacts] = useState<any[]>([]);

  // Generated Result
  const [generatedTitle, setGeneratedTitle] = useState("");
  const [generatedContent, setGeneratedContent] = useState("");
  const [charCount, setCharCount] = useState(0);
  const [estDuration, setEstDuration] = useState(0);

  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isApproved, setIsApproved] = useState(true);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Saved templates
  const [savedMessages, setSavedMessages] = useState<any[]>([]);

  useEffect(() => {
    loadInitialData();
  }, []);

  const loadInitialData = async () => {
    try {
      const [c, m] = await Promise.all([
        api.listContacts().catch(() => []),
        api.listMessages().catch(() => [])
      ]);
      setContacts(c);
      setSavedMessages(m);
    } catch (e) {
      console.error(e);
    }
  };

  const handleGenerateAI = async () => {
    if (!prompt.trim()) {
      setStatusMessage({ type: "error", text: "Please enter your call intent description." });
      return;
    }

    setIsGenerating(true);
    setStatusMessage(null);

    try {
      const res = await api.aiSuggest({
        intent_description: prompt,
        target_language: targetLanguage,
        tone: tone,
        recipient_name: recipientName
      });

      setGeneratedTitle(res.suggested_title);
      setGeneratedContent(res.suggested_content);
      setCharCount(res.character_count);
      setEstDuration(res.estimated_audio_duration_seconds);
      setIsApproved(true);
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e.message || "Failed to generate AI suggestion." });
    } finally {
      setIsGenerating(false);
    }
  };

  const handleSaveMessage = async () => {
    if (!generatedContent.trim()) {
      setStatusMessage({ type: "error", text: "Cannot save an empty message." });
      return;
    }

    if (!isApproved) {
      setStatusMessage({ type: "error", text: "Please check 'Confirm and approve message' before saving." });
      return;
    }

    setIsSaving(true);
    setStatusMessage(null);

    try {
      await api.createMessage({
        title: generatedTitle || `Message (${targetLanguage.toUpperCase()})`,
        content: generatedContent,
        language: targetLanguage,
        tone: tone,
        is_ai_generated: true,
        is_approved_by_user: isApproved,
        original_prompt: prompt
      });

      setStatusMessage({ type: "success", text: "Message saved to your template library!" });
      loadInitialData();
    } catch (e: any) {
      setStatusMessage({ type: "error", text: e.message || "Failed to save message." });
    } finally {
      setIsSaving(false);
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      {/* Header */}
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
          <Sparkles className="w-7 h-7 text-brand-500" />
          AI Message Assistant
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          Compose polite, culturally nuanced voice call scripts in Kannada (ಕನ್ನಡ), Hindi (हिंदी), or English.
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

      {/* Editor Two-Column Layout */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Left: Input & Prompt Parameters */}
        <div className="glass-card p-6 space-y-4">
          <h3 className="text-sm font-bold text-slate-900 dark:text-white pb-2 border-b border-slate-200 dark:border-slate-800">
            1. Define Message Intent & Style
          </h3>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Recipient Name (Optional)
            </label>
            <input
              type="text"
              value={recipientName}
              onChange={(e) => setRecipientName(e.target.value)}
              placeholder="e.g. Suresh, Dr. Ananya, Vikram"
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
            />
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Target Language
              </label>
              <select
                value={targetLanguage}
                onChange={(e) => setTargetLanguage(e.target.value as any)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium"
              >
                <option value="en">English (Indian)</option>
                <option value="kn">ಕನ್ನಡ (Kannada)</option>
                <option value="hi">हिंदी (Hindi)</option>
              </select>
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Spoken Tone
              </label>
              <select
                value={tone}
                onChange={(e) => setTone(e.target.value as any)}
                className="w-full px-3 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium"
              >
                <option value="polite">Polite Reminder</option>
                <option value="formal">Formal Business</option>
                <option value="friendly">Friendly / Personal</option>
                <option value="urgent">Urgent Follow-up</option>
              </select>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              What should this call convey?
            </label>
            <textarea
              rows={4}
              value={prompt}
              onChange={(e) => setPrompt(e.target.value)}
              placeholder="e.g. Remind them about the rent payment due this Friday, or confirm their clinic appointment tomorrow at 10 AM."
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none leading-relaxed"
            />
          </div>

          <button
            onClick={handleGenerateAI}
            disabled={isGenerating}
            className="w-full py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all flex items-center justify-center gap-2 disabled:opacity-50"
          >
            <Sparkles className="w-4 h-4" />
            {isGenerating ? "Drafting Spoken Script..." : "Generate AI Spoken Script"}
          </button>
        </div>

        {/* Right: AI Output & Approval */}
        <div className="glass-card p-6 space-y-4 flex flex-col justify-between">
          <div className="space-y-4">
            <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
              <h3 className="text-sm font-bold text-slate-900 dark:text-white">
                2. Review & Explicit User Approval
              </h3>
              {charCount > 0 && (
                <div className="flex items-center gap-2 text-[10px] text-slate-500">
                  <span>{charCount} chars</span>
                  <span>•</span>
                  <span className="flex items-center gap-1">
                    <Clock className="w-3 h-3 text-brand-500" /> ~{estDuration}s
                  </span>
                </div>
              )}
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Script Title
              </label>
              <input
                type="text"
                value={generatedTitle}
                onChange={(e) => setGeneratedTitle(e.target.value)}
                placeholder="Title will appear after generation"
                className="w-full px-3.5 py-1.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Spoken Phone Dialogue (Editable)
              </label>
              <textarea
                rows={6}
                value={generatedContent}
                onChange={(e) => {
                  setGeneratedContent(e.target.value);
                  setCharCount(e.target.value.length);
                  setEstDuration(Math.round((e.target.value.length / 14) * 10) / 10);
                }}
                placeholder="Your generated spoken script in the selected Indian language will appear here. You can manually edit any words before scheduling."
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium leading-relaxed"
              />
            </div>

            {/* Strict Explicit Approval Control (Phase 8 Requirement) */}
            <div className="p-3.5 rounded-xl bg-brand-50/70 dark:bg-brand-950/40 border border-brand-200 dark:border-brand-800 flex items-start gap-2.5">
              <input
                type="checkbox"
                id="explicitApproval"
                checked={isApproved}
                onChange={(e) => setIsApproved(e.target.checked)}
                className="mt-0.5 rounded text-brand-600 focus:ring-brand-500"
              />
              <label htmlFor="explicitApproval" className="text-xs text-slate-700 dark:text-slate-300 leading-tight">
                <span className="font-bold text-slate-900 dark:text-white block mb-0.5">
                  Confirm and approve message
                </span>
                I have verified this message content, language formulation, and recipient intent before scheduling.
              </label>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-3 border-t border-slate-200 dark:border-slate-800">
            <button
              onClick={handleSaveMessage}
              disabled={isSaving || !generatedContent}
              className="flex-1 py-2 rounded-xl text-xs font-bold text-slate-700 dark:text-slate-200 border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center justify-center gap-1.5 disabled:opacity-50"
            >
              <Save className="w-3.5 h-3.5" />
              {isSaving ? "Saving..." : "Save to Templates"}
            </button>
            <Link
              href="/schedules"
              className="flex-1 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow flex items-center justify-center gap-1.5"
            >
              Proceed to Schedule
              <ArrowRight className="w-3.5 h-3.5" />
            </Link>
          </div>
        </div>
      </div>

      {/* Saved Templates Section */}
      <div className="glass-card p-6 space-y-4">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <BookOpen className="w-4 h-4 text-brand-500" />
          Saved Message Templates ({savedMessages.length})
        </h3>

        {savedMessages.length === 0 ? (
          <p className="text-xs text-slate-500 py-4 text-center">
            No saved templates yet. Generated and approved scripts will be stored here.
          </p>
        ) : (
          <div className="grid grid-cols-1 md:grid-cols-2 gap-3">
            {savedMessages.map((msg) => (
              <div
                key={msg.id}
                className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 space-y-2"
              >
                <div className="flex items-center justify-between">
                  <span className="text-xs font-bold text-slate-900 dark:text-white">
                    {msg.title}
                  </span>
                  <span className="text-[10px] uppercase font-bold px-1.5 py-0.5 rounded bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300">
                    {msg.language} • {msg.tone}
                  </span>
                </div>
                <p className="text-xs text-slate-600 dark:text-slate-300 line-clamp-2">
                  {msg.content}
                </p>
                <div className="flex items-center justify-between pt-1 text-[11px]">
                  <button
                    onClick={() => {
                      setGeneratedTitle(msg.title);
                      setGeneratedContent(msg.content);
                      setTargetLanguage(msg.language);
                      setTone(msg.tone);
                      setCharCount(msg.content.length);
                      setEstDuration(Math.round((msg.content.length / 14) * 10) / 10);
                    }}
                    className="text-brand-600 font-semibold hover:underline"
                  >
                    Load into Editor
                  </button>
                  <span className="text-slate-400">
                    {new Date(msg.created_at).toLocaleDateString()}
                  </span>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
