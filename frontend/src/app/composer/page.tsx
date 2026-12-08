"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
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
  Copy,
  Mic,
  Users,
  Play,
  Pause,
  Mail,
  MessageSquareText,
  RefreshCw
} from "lucide-react";
import { api } from "@/lib/api";
import { useAuth } from "@/lib/auth-context";
import type { CommunicationDeliveryItem, CommunicationDeliverySummary, DeliveryChannel } from "@/types/callmate";

export default function ComposerPage() {
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  const [prompt, setPrompt] = useState("");
  const [targetLanguage, setTargetLanguage] = useState<"en" | "kn" | "hi">("en");
  const [tone, setTone] = useState<"polite" | "formal" | "friendly" | "urgent">("polite");
  const [recipientName, setRecipientName] = useState("");
  const [selectedContactId, setSelectedContactId] = useState<number | "">("");
  const [contacts, setContacts] = useState<any[]>([]);

  // Generated Result
  const [generatedTitle, setGeneratedTitle] = useState("");
  const [generatedContent, setGeneratedContent] = useState("");
  const [charCount, setCharCount] = useState(0);
  const [estDuration, setEstDuration] = useState(0);

  const [isGenerating, setIsGenerating] = useState(false);
  const [isSaving, setIsSaving] = useState(false);
  const [isApproved, setIsApproved] = useState(true);
  const [selectedVoice, setSelectedVoice] = useState<"male" | "female">("male");
  const [isPlayingPreview, setIsPlayingPreview] = useState(false);
  const [statusMessage, setStatusMessage] = useState<{ type: "success" | "error"; text: string } | null>(null);

  // Saved templates & SMS/Email delivery tracking
  const [savedMessages, setSavedMessages] = useState<any[]>([]);
  const [deliveries, setDeliveries] = useState<CommunicationDeliveryItem[]>([]);
  const [deliverySummary, setDeliverySummary] = useState<CommunicationDeliverySummary>({
    total: 0,
    sent: 0,
    logged_dev: 0,
    failed: 0,
    sms_count: 0,
    email_count: 0,
  });
  const [deliveryChannel, setDeliveryChannel] = useState<DeliveryChannel>("SMS");
  const [deliveryRecipient, setDeliveryRecipient] = useState("");
  const [deliverySubject, setDeliverySubject] = useState("");
  const [confirmDeliverySend, setConfirmDeliverySend] = useState(false);
  const [isSendingCommunication, setIsSendingCommunication] = useState(false);

  useEffect(() => {
    return () => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
    };
  }, []);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
      return;
    }
    if (user) {
      loadInitialData();
    }
  }, [user, authLoading, router]);

  const loadInitialData = async () => {
    if (!user) return;
    try {
      const [c, m, deliv] = await Promise.all([
        api.listContacts().catch(() => []),
        api.listMessages().catch(() => []),
        api.listDeliveries(undefined, 20).catch(() => null),
      ]);
      setContacts(c);
      setSavedMessages(m);
      if (deliv) {
        setDeliveries(deliv.items || []);
        setDeliverySummary(deliv.summary);
      }

      if (typeof window !== "undefined") {
        const paramContactId = Number(new URLSearchParams(window.location.search).get("contact_id") || 0);
        if (paramContactId && c.some((item: any) => item.id === paramContactId)) {
          const found = c.find((item: any) => item.id === paramContactId);
          setSelectedContactId(paramContactId);
          setRecipientName(found.name);
          setDeliveryRecipient(found.phone || found.email || "");
          if (found.preferred_language && ["en", "kn", "hi"].includes(found.preferred_language)) {
            setTargetLanguage(found.preferred_language);
          }
        }
      }
    } catch (e: any) {
      if (e?.status === 401) {
        router.push("/login");
      }
    }
  };

  const handleSendCommunication = async (e: React.FormEvent) => {
    e.preventDefault();
    const content = (generatedContent || prompt).trim();
    if (!content) {
      setStatusMessage({ type: "error", text: "Compose or draft a message before sending SMS or Email." });
      return;
    }
    if (!deliveryRecipient.trim()) {
      setStatusMessage({
        type: "error",
        text: `Enter a recipient ${deliveryChannel === "EMAIL" ? "email address" : "phone number"}.`,
      });
      return;
    }
    if (!confirmDeliverySend) {
      setStatusMessage({
        type: "error",
        text: "Please check the confirmation box before sending SMS or Email.",
      });
      return;
    }

    setIsSendingCommunication(true);
    setStatusMessage(null);
    try {
      const res = await api.sendCommunication({
        channel: deliveryChannel,
        contact_id: selectedContactId ? Number(selectedContactId) : undefined,
        recipient: deliveryRecipient.trim(),
        subject: deliveryChannel === "EMAIL" ? deliverySubject.trim() || generatedTitle || "CallMate AI Message" : undefined,
        content,
        language: targetLanguage,
        confirmed: true,
      });
      setStatusMessage({
        type: res.status === "FAILED" ? "error" : "success",
        text:
          res.status === "SENT"
            ? `${res.channel} sent to ${res.recipient} via ${res.provider}.`
            : res.status === "LOGGED_DEV"
            ? `${res.channel} logged for ${res.recipient} (${res.provider} — configure SMTP/Twilio for live dispatch).`
            : `${res.channel} failed: ${res.error_detail || "Delivery error"}`,
      });
      setConfirmDeliverySend(false);
      await loadInitialData();
    } catch (err: any) {
      setStatusMessage({ type: "error", text: err?.message || "Failed to dispatch communication." });
    } finally {
      setIsSendingCommunication(false);
    }
  };

  const handleGenerateAI = async (
    overrideLanguage?: "en" | "kn" | "hi",
    overrideTone?: "polite" | "formal" | "friendly" | "urgent"
  ) => {
    const activeIntent = (prompt || generatedContent).trim();
    const activeLanguage = overrideLanguage || targetLanguage;
    const activeTone = overrideTone || tone;
    if (!activeIntent) {
      setStatusMessage({ type: "error", text: "Please enter your call message or intent first." });
      return;
    }

    setIsGenerating(true);
    setStatusMessage(null);

    try {
      const res = await api.aiSuggest({
        intent_description: activeIntent,
        target_language: activeLanguage,
        tone: activeTone,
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

  const handleToggleVoicePreview = () => {
    if (typeof window === "undefined") return;
    if (isPlayingPreview) {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      setIsPlayingPreview(false);
      return;
    }
    const textToSpeak = (generatedContent || prompt || "Hello, this is CallMate AI speaking on your behalf.").trim();
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(textToSpeak);
      utt.lang = targetLanguage === "kn" ? "kn-IN" : targetLanguage === "hi" ? "hi-IN" : "en-IN";
      utt.pitch = selectedVoice === "female" ? 1.15 : 0.92;
      utt.rate = 1.0;
      utt.onend = () => setIsPlayingPreview(false);
      utt.onerror = () => setIsPlayingPreview(false);
      window.speechSynthesis.speak(utt);
      setIsPlayingPreview(true);
    } else {
      setIsPlayingPreview(true);
      setTimeout(() => setIsPlayingPreview(false), 2500);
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

  if (authLoading) {
    return (
      <div className="min-h-[50vh] flex flex-col items-center justify-center space-y-3">
        <div className="w-8 h-8 border-3 border-indigo-600 border-t-transparent rounded-full animate-spin" />
        <p className="text-xs text-slate-500 font-medium">Checking authentication...</p>
      </div>
    );
  }

  if (!user) {
    return null;
  }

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

      {/* 3-Step Wizard Breadcrumb Stepper matching Reference Design */}
      <div className="flex items-center justify-center gap-2 sm:gap-4 py-2 text-xs font-semibold">
        <div className="flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-brand-600 text-white shadow-glow">
          <span className="w-4 h-4 rounded-full bg-white text-brand-700 flex items-center justify-center text-[10px] font-bold">1</span>
          <span>Compose</span>
        </div>
        <span className="text-slate-300 dark:text-slate-700">──</span>
        <Link href="/voices" className="flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-500 hover:text-slate-900 dark:hover:text-white transition-colors">
          <span className="w-4 h-4 rounded-full bg-slate-300 dark:bg-slate-700 text-slate-700 dark:text-slate-300 flex items-center justify-center text-[10px] font-bold">2</span>
          <span>Voice</span>
        </Link>
        <span className="text-slate-300 dark:text-slate-700">──</span>
        <Link href="/schedules" className="flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-500 hover:text-slate-900 dark:hover:text-white transition-colors">
          <span className="w-4 h-4 rounded-full bg-slate-300 dark:bg-slate-700 text-slate-700 dark:text-slate-300 flex items-center justify-center text-[10px] font-bold">3</span>
          <span>Schedule</span>
        </Link>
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

      {/* Editor Two-Column Layout (Card 4 in Reference Design) */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Left: Message Editor & Parameters (7 cols) */}
        <div className="lg:col-span-7 glass-card p-6 space-y-4">
          <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white">
              Message Content
            </h3>
            <span className={`text-xs font-semibold px-2 py-0.5 rounded-md ${
              charCount > 160 ? "bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300" : "bg-slate-100 dark:bg-slate-800 text-slate-500"
            }`}>
              {charCount} / 160 chars
            </span>
          </div>

          {/* Contact Recipient Selection */}
          <div>
            <div className="flex items-center justify-between mb-1">
              <label className="text-xs font-semibold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <Users className="w-3.5 h-3.5 text-brand-500" />
                <span>Contact Recipient (Optional)</span>
              </label>
              <Link
                href="/contacts"
                className="text-[11px] font-semibold text-brand-600 hover:underline"
              >
                + Manage Contacts
              </Link>
            </div>
            {contacts.length > 0 ? (
              <select
                value={selectedContactId}
                onChange={(e) => {
                  const val = e.target.value;
                  setSelectedContactId(val ? Number(val) : "");
                  if (val) {
                    const c = contacts.find((item) => item.id === Number(val));
                    if (c) {
                      setRecipientName(c.name);
                      setDeliveryRecipient(deliveryChannel === "EMAIL" ? c.email || "" : c.phone || "");
                      if (c.preferred_language && ["en", "kn", "hi"].includes(c.preferred_language)) {
                        setTargetLanguage(c.preferred_language);
                      }
                    }
                  } else {
                    setRecipientName("");
                  }
                }}
                className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none font-medium mb-1.5"
              >
                <option value="">No contact selected (Manual)</option>
                {contacts.map((c) => (
                  <option key={c.id} value={c.id}>
                    {c.name} ({c.phone}) {c.company ? `• ${c.company}` : ""}
                  </option>
                ))}
              </select>
            ) : null}
            <input
              type="text"
              value={recipientName}
              onChange={(e) => {
                setRecipientName(e.target.value);
                setSelectedContactId("");
              }}
              placeholder="e.g. Ramesh Kumar, Priya Sharma, or Dr. Ananya..."
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white placeholder-slate-400 focus:ring-2 focus:ring-brand-500 outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              Spoken Phone Dialogue
            </label>
            <textarea
              rows={5}
              value={generatedContent || prompt}
              onChange={(e) => {
                const val = e.target.value;
                setGeneratedContent(val);
                setPrompt(val);
                setCharCount(val.length);
                setEstDuration(Math.round((val.length / 14) * 10) / 10);
              }}
              placeholder="Type your message or intent here (e.g., Hi Priya, reminding you about our tomorrow design review meeting at 11 AM IST)..."
              className="w-full px-3.5 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs text-slate-900 dark:text-white focus:ring-2 focus:ring-brand-500 outline-none leading-relaxed font-medium"
            />
          </div>

          {/* Language Selection Buttons from Reference Design */}
          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1.5">
              Spoken Language
            </label>
            <div className="grid grid-cols-3 gap-2">
              {[
                { id: "kn", label: "ಕನ್ನಡ (Kannada)" },
                { id: "en", label: "English (Indian)" },
                { id: "hi", label: "हिंदी (Hindi)" }
              ].map((lang) => (
                <button
                  key={lang.id}
                  type="button"
                  onClick={() => setTargetLanguage(lang.id as any)}
                  className={`py-2 px-3 rounded-xl text-xs font-bold transition-all border ${
                    targetLanguage === lang.id
                      ? "bg-brand-600 text-white border-brand-500 shadow-glow"
                      : "bg-slate-100 dark:bg-slate-800/80 text-slate-700 dark:text-slate-300 border-slate-200 dark:border-slate-700 hover:border-brand-400"
                  }`}
                >
                  {lang.label}
                </button>
              ))}
            </div>
          </div>

          {/* Quick Action Buttons */}
          <div className="flex flex-wrap items-center gap-2 pt-1">
            <button
              type="button"
              onClick={() => handleGenerateAI()}
              disabled={isGenerating || (!prompt && !generatedContent)}
              className="px-4 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all flex items-center gap-1.5 disabled:opacity-50"
            >
              <Sparkles className="w-3.5 h-3.5" />
              {isGenerating ? "Processing..." : "Rewrite with AI"}
            </button>
            <button
              type="button"
              onClick={() => {
                const nextLang = targetLanguage === "kn" ? "hi" : targetLanguage === "hi" ? "en" : "kn";
                setTargetLanguage(nextLang);
                handleGenerateAI(nextLang);
              }}
              disabled={isGenerating || (!prompt && !generatedContent)}
              className="px-3.5 py-2 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 glass hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors flex items-center gap-1.5 disabled:opacity-50"
            >
              <Languages className="w-3.5 h-3.5 text-brand-500" />
              Translate
            </button>
          </div>

          {/* Voice Selector & Audio Waveform Preview matching Screen 5 */}
          <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-slate-50/70 dark:bg-slate-900/50 space-y-3">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2.5">
                <div className="w-8 h-8 rounded-lg bg-brand-100 dark:bg-brand-900/60 text-brand-600 flex items-center justify-center">
                  <Mic className="w-4 h-4" />
                </div>
                <div>
                  <p className="text-xs font-bold text-slate-900 dark:text-white">
                    AI Voice ({selectedVoice === "male" ? "Male" : "Female"})
                  </p>
                  <p className="text-[10px] text-slate-500">
                    Calibrated for {targetLanguage === "kn" ? "Kannada" : targetLanguage === "hi" ? "Hindi" : "English"}
                  </p>
                </div>
              </div>
              <div className="flex items-center gap-1 bg-white dark:bg-slate-800 p-0.5 rounded-lg border border-slate-200 dark:border-slate-700 text-[11px] font-semibold">
                <button
                  type="button"
                  onClick={() => setSelectedVoice("male")}
                  className={`px-2.5 py-1 rounded-md transition-colors ${selectedVoice === "male" ? "bg-brand-600 text-white" : "text-slate-500"}`}
                >
                  Male
                </button>
                <button
                  type="button"
                  onClick={() => setSelectedVoice("female")}
                  className={`px-2.5 py-1 rounded-md transition-colors ${selectedVoice === "female" ? "bg-brand-600 text-white" : "text-slate-500"}`}
                >
                  Female
                </button>
              </div>
            </div>

            <div className="flex items-center justify-between gap-3 pt-1">
              <button
                type="button"
                onClick={handleToggleVoicePreview}
                className="w-8 h-8 rounded-full bg-brand-600 hover:bg-brand-500 text-white flex items-center justify-center shadow-sm shrink-0"
                aria-label={isPlayingPreview ? "Stop preview" : "Play preview"}
              >
                {isPlayingPreview ? <Pause className="w-3.5 h-3.5" /> : <Play className="w-3.5 h-3.5 fill-white ml-0.5" />}
              </button>
              <div className="flex-1 flex items-center gap-1 h-5">
                {[30, 55, 75, 45, 90, 60, 40, 80, 50, 70, 35, 65, 85, 45, 60, 40].map((h, i) => (
                  <span
                    key={i}
                    style={{ height: `${h}%` }}
                    className={`flex-1 rounded-full ${isPlayingPreview ? "bg-brand-500 animate-pulse" : "bg-brand-400/60"}`}
                  />
                ))}
              </div>
              <span className="text-[11px] font-mono text-slate-500 shrink-0">~{estDuration || 3.5}s</span>
            </div>
          </div>

          {/* User Confirmation & Next Step */}
          <div className="space-y-3 pt-2">
            <div className="p-3 rounded-xl bg-brand-50/60 dark:bg-brand-950/30 border border-brand-200 dark:border-brand-900/40 flex items-center gap-2.5">
              <input
                type="checkbox"
                id="confirmApprove"
                checked={isApproved}
                onChange={(e) => setIsApproved(e.target.checked)}
                className="rounded text-brand-600 focus:ring-brand-500"
              />
              <label htmlFor="confirmApprove" className="text-xs text-slate-700 dark:text-slate-300">
                I verify and approve this message script for phone delivery.
              </label>
            </div>

            <div className="flex items-center gap-3">
              <button
                onClick={handleSaveMessage}
                disabled={isSaving || !generatedContent}
                className="flex-1 py-2.5 rounded-xl text-xs font-bold text-slate-700 dark:text-slate-200 border border-slate-300 dark:border-slate-700 hover:bg-slate-100 dark:hover:bg-slate-800 flex items-center justify-center gap-1.5 disabled:opacity-50"
              >
                <Save className="w-3.5 h-3.5" />
                {isSaving ? "Saving..." : "Save Template"}
              </button>
              <Link
                href={selectedContactId ? `/schedules?contact_id=${selectedContactId}` : "/schedules"}
                className="flex-1 py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow flex items-center justify-center gap-1.5"
              >
                Next: Schedule Call
                <ArrowRight className="w-3.5 h-3.5" />
              </Link>
            </div>
          </div>
        </div>

        {/* Right: AI Suggestions Panel (5 cols) matching Card 4 in Reference */}
        <div className="lg:col-span-5 space-y-3">
          <div className="flex items-center justify-between pb-1">
            <h3 className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
              <Sparkles className="w-3.5 h-3.5 text-brand-500" />
              AI Suggestions
            </h3>
            <span className="text-[10px] text-slate-500">Click to apply</span>
          </div>

          {/* Suggestion Card 1: Friendly */}
          <div className="glass-card p-4 space-y-2 border-l-4 border-l-blue-500 hover:border-brand-400 transition-all">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-blue-600 dark:text-blue-400">Make it more friendly</span>
              <button
                type="button"
                disabled={isGenerating}
                onClick={() => {
                  setTone("friendly");
                  handleGenerateAI(targetLanguage, "friendly");
                }}
                className="text-[11px] font-bold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 disabled:opacity-50"
              >
                Apply <Check className="w-3 h-3" />
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Rewrites your draft in a warm, conversational tone.
            </p>
          </div>

          {/* Suggestion Card 2: Professional */}
          <div className="glass-card p-4 space-y-2 border-l-4 border-l-purple-500 hover:border-brand-400 transition-all">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-purple-600 dark:text-purple-400">Make it more formal</span>
              <button
                type="button"
                disabled={isGenerating}
                onClick={() => {
                  setTone("formal");
                  handleGenerateAI(targetLanguage, "formal");
                }}
                className="text-[11px] font-bold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 disabled:opacity-50"
              >
                Apply <Check className="w-3 h-3" />
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Adapts your script for professional or business calls.
            </p>
          </div>

          {/* Suggestion Card 3: Kannada Native */}
          <div className="glass-card p-4 space-y-2 border-l-4 border-l-amber-500 hover:border-brand-400 transition-all">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-amber-600 dark:text-amber-400">Translate to Kannada (ಕನ್ನಡ)</span>
              <button
                type="button"
                disabled={isGenerating}
                onClick={() => {
                  setTargetLanguage("kn");
                  handleGenerateAI("kn", tone);
                }}
                className="text-[11px] font-bold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 disabled:opacity-50"
              >
                Apply <Check className="w-3 h-3" />
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Generates your spoken script in polite Kannada phrasing.
            </p>
          </div>

          {/* Suggestion Card 4: Hindi Native */}
          <div className="glass-card p-4 space-y-2 border-l-4 border-l-emerald-500 hover:border-brand-400 transition-all">
            <div className="flex items-center justify-between">
              <span className="text-xs font-bold text-emerald-600 dark:text-emerald-400">Translate to Hindi (हिंदी)</span>
              <button
                type="button"
                disabled={isGenerating}
                onClick={() => {
                  setTargetLanguage("hi");
                  handleGenerateAI("hi", tone);
                }}
                className="text-[11px] font-bold text-brand-600 dark:text-brand-400 hover:underline flex items-center gap-1 disabled:opacity-50"
              >
                Apply <Check className="w-3 h-3" />
              </button>
            </div>
            <p className="text-xs text-slate-600 dark:text-slate-300 leading-relaxed">
              Generates your spoken script in natural Hindi phrasing.
            </p>
          </div>
        </div>
      </div>

      {/* Direct SMS & Email Dispatch + Live Delivery Status */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form onSubmit={handleSendCommunication} className="lg:col-span-5 glass-card p-6 space-y-4">
          <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Send className="w-4 h-4 text-brand-500" />
              <span>Send Follow-up SMS / Email</span>
            </h3>
            <div className="inline-flex rounded-xl bg-slate-100 dark:bg-slate-800 p-0.5 text-[11px] font-bold">
              {(["SMS", "EMAIL"] as const).map((ch) => (
                <button
                  key={ch}
                  type="button"
                  onClick={() => {
                    setDeliveryChannel(ch);
                    if (selectedContactId) {
                      const c = contacts.find((item) => item.id === Number(selectedContactId));
                      if (c) setDeliveryRecipient(ch === "EMAIL" ? c.email || "" : c.phone || "");
                    }
                  }}
                  className={`px-2.5 py-1 rounded-lg transition-colors ${
                    deliveryChannel === ch
                      ? "bg-white dark:bg-slate-900 text-brand-600 dark:text-brand-400 shadow-2xs"
                      : "text-slate-500"
                  }`}
                >
                  {ch}
                </button>
              ))}
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
              {deliveryChannel === "EMAIL" ? "Recipient Email" : "Recipient Phone"}
            </label>
            <input
              type={deliveryChannel === "EMAIL" ? "email" : "text"}
              value={deliveryRecipient}
              onChange={(e) => setDeliveryRecipient(e.target.value)}
              placeholder={deliveryChannel === "EMAIL" ? "recipient@example.com" : "+919876543210"}
              className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs outline-none focus:ring-2 focus:ring-brand-500"
            />
          </div>

          {deliveryChannel === "EMAIL" && (
            <div>
              <label className="block text-xs font-semibold text-slate-700 dark:text-slate-300 mb-1">
                Email Subject
              </label>
              <input
                type="text"
                value={deliverySubject}
                onChange={(e) => setDeliverySubject(e.target.value)}
                placeholder={generatedTitle || "Follow-up from CallMate AI"}
                className="w-full px-3.5 py-2 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/70 dark:bg-slate-900/70 text-xs outline-none focus:ring-2 focus:ring-brand-500"
              />
            </div>
          )}

          <label className="flex items-start gap-2 text-xs text-slate-700 dark:text-slate-300 cursor-pointer">
            <input
              type="checkbox"
              checked={confirmDeliverySend}
              onChange={(e) => setConfirmDeliverySend(e.target.checked)}
              className="mt-0.5 rounded text-brand-600 focus:ring-brand-500"
            />
            <span>I confirm sending the composed script above via {deliveryChannel}.</span>
          </label>

          <button
            type="submit"
            disabled={isSendingCommunication || !confirmDeliverySend}
            className="w-full py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow disabled:opacity-50 flex items-center justify-center gap-1.5"
          >
            {deliveryChannel === "EMAIL" ? <Mail className="w-3.5 h-3.5" /> : <MessageSquareText className="w-3.5 h-3.5" />}
            <span>{isSendingCommunication ? "Dispatching..." : `Confirm & Send ${deliveryChannel}`}</span>
          </button>
        </form>

        <div className="lg:col-span-7 glass-card p-6 space-y-4">
          <div className="flex flex-wrap items-center justify-between gap-2 pb-2 border-b border-slate-200 dark:border-slate-800">
            <div>
              <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
                <Mail className="w-4 h-4 text-brand-500" />
                <span>SMS &amp; Email Delivery Status</span>
              </h3>
              <p className="text-[11px] text-slate-400">
                SMTP: {deliverySummary.smtp_configured ? "Configured" : "Dev Log (set SMTP_HOST)"} • SMS:{" "}
                {deliverySummary.sms_configured ? "Twilio Live" : "Dev Log (set Twilio)"}
              </p>
            </div>
            <div className="flex items-center gap-1.5 text-[10px] font-bold">
              <span className="px-2 py-0.5 rounded-full bg-emerald-50 text-emerald-700 dark:bg-emerald-950/50 dark:text-emerald-300">
                Sent: {deliverySummary.sent}
              </span>
              <span className="px-2 py-0.5 rounded-full bg-blue-50 text-blue-700 dark:bg-blue-950/50 dark:text-blue-300">
                Dev Log: {deliverySummary.logged_dev}
              </span>
              <span className="px-2 py-0.5 rounded-full bg-rose-50 text-rose-700 dark:bg-rose-950/50 dark:text-rose-300">
                Failed: {deliverySummary.failed}
              </span>
              <button
                type="button"
                onClick={loadInitialData}
                aria-label="Refresh delivery status"
                className="p-1 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500"
              >
                <RefreshCw className="w-3.5 h-3.5" />
              </button>
            </div>
          </div>

          {deliveries.length === 0 ? (
            <p className="text-xs text-slate-500 py-8 text-center">
              No SMS or Email deliveries logged yet. Send a confirmed follow-up on the left to track delivery status.
            </p>
          ) : (
            <div className="space-y-2.5 max-h-72 overflow-y-auto pr-1">
              {deliveries.map((d) => (
                <div
                  key={d.id}
                  className="p-3 rounded-xl border border-slate-200/80 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex flex-col sm:flex-row sm:items-center justify-between gap-2 text-xs"
                >
                  <div className="min-w-0">
                    <div className="flex items-center gap-2 flex-wrap">
                      <span className="text-[10px] font-bold uppercase px-2 py-0.5 rounded-full bg-slate-100 dark:bg-slate-800 text-slate-700 dark:text-slate-300">
                        {d.channel}
                      </span>
                      <span className="font-bold text-slate-900 dark:text-white truncate">
                        {d.contact_name ? `${d.contact_name} (${d.recipient})` : d.recipient}
                      </span>
                    </div>
                    <p className="text-[11px] text-slate-500 dark:text-slate-400 truncate mt-1">
                      {d.message_preview}
                    </p>
                  </div>

                  <div className="flex items-center gap-2 shrink-0">
                    <span
                      className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full ${
                        d.status === "SENT"
                          ? "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300"
                          : d.status === "FAILED"
                          ? "bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300"
                          : "bg-blue-100 text-blue-700 dark:bg-blue-950/60 dark:text-blue-300"
                      }`}
                    >
                      {d.status.replace("_", " ")}
                    </span>
                    <span className="text-[10px] text-slate-400 font-mono">{d.provider}</span>
                  </div>
                </div>
              ))}
            </div>
          )}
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
                      setPrompt(msg.content);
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
