"use client";

import React, { useEffect, useRef, useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Bot, Brain, Sparkles } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import DashboardSidebar from "@/components/DashboardSidebar";
import AssistantChat from "@/components/AssistantChat";
import VoiceAssistantPanel, { type VoiceAssistantHandle } from "@/components/VoiceAssistantPanel";
import type { SupportedLanguage } from "@/types/callmate";

export default function AssistantPage() {
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  const [language, setLanguage] = useState<SupportedLanguage>("en");
  const [selectedVoice, setSelectedVoice] = useState("alloy");
  const [autoSpeak, setAutoSpeak] = useState(true);
  const [pendingVoiceTranscript, setPendingVoiceTranscript] = useState<string | null>(null);
  const voicePanelRef = useRef<VoiceAssistantHandle | null>(null);

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
      return;
    }
    if (user) {
      if (user.preferred_language === "hi" || user.preferred_language === "kn" || user.preferred_language === "en") {
        setLanguage(user.preferred_language);
      }
      if (user.preferred_voice) {
        setSelectedVoice(user.preferred_voice);
      }
    }
  }, [user, authLoading, router]);

  if (authLoading || !user) {
    return (
      <div className="py-24 text-center space-y-3">
        <div className="w-9 h-9 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-medium">Loading CallMate AI Assistant...</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col lg:flex-row gap-6">
      <DashboardSidebar />

      <div className="flex-1 min-w-0 space-y-6">
        <div className="glass-card p-5 sm:p-6 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-brand-600 to-indigo-600 text-white flex items-center justify-center shadow-glow">
              <Bot className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2">
                <span>AI &amp; Voice Assistant</span>
                <Sparkles className="w-4 h-4 text-brand-500" />
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Converse naturally by text or voice in English, Hindi, and Kannada
              </p>
            </div>
          </div>

          <Link
            href="/memory"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold border border-indigo-200 dark:border-indigo-800 bg-indigo-50/70 dark:bg-indigo-950/40 text-indigo-700 dark:text-indigo-300 hover:bg-indigo-100 transition-colors"
          >
            <Brain className="w-4 h-4" />
            <span>Personal AI Memory</span>
          </Link>
        </div>

        <div className="grid grid-cols-1 xl:grid-cols-12 gap-6 items-start">
          <div className="xl:col-span-8">
            <AssistantChat
              language={language}
              onLanguageChange={setLanguage}
              selectedVoice={selectedVoice}
              voiceMode={autoSpeak}
              pendingVoiceTranscript={pendingVoiceTranscript}
              onConsumeVoiceTranscript={() => setPendingVoiceTranscript(null)}
              onSpeakReply={(text, replyLang) => {
                if (autoSpeak) {
                  voicePanelRef.current?.speakText(text, replyLang);
                }
              }}
            />
          </div>

          <div className="xl:col-span-4">
            <VoiceAssistantPanel
              ref={voicePanelRef}
              language={language}
              onLanguageChange={setLanguage}
              selectedVoice={selectedVoice}
              onVoiceChange={setSelectedVoice}
              autoSpeak={autoSpeak}
              onAutoSpeakChange={setAutoSpeak}
              onVoiceTranscript={(transcript) => setPendingVoiceTranscript(transcript)}
            />
          </div>
        </div>
      </div>
    </div>
  );
}
