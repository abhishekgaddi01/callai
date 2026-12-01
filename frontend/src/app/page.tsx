"use client";

import React, { useState } from "react";
import Link from "next/link";
import { useAuth } from "@/lib/auth-context";
import {
  PhoneCall,
  Sparkles,
  Mic,
  Calendar,
  ShieldCheck,
  Languages,
  CheckCircle2,
  ArrowRight,
  Play,
  Pause,
  Clock,
  Lock,
  FileText,
  Users,
  History,
  Bell,
  Repeat,
  BarChart2,
  CalendarDays,
  UserCheck,
  Volume2,
  Smartphone,
  Shield
} from "lucide-react";

export default function LandingPage() {
  const { user, isAdmin } = useAuth();

  // Interactive Voice & Language Demo state
  const [selectedLang, setSelectedLang] = useState<"en" | "kn" | "hi">("en");
  const [isPlayingDemo, setIsPlayingDemo] = useState(false);

  const demoMessages = {
    en: {
      label: "English",
      text: "Hi Mom, I hope you are doing well! I will call you tomorrow at 10:00 AM.",
      voice: "AI Voice (English - Indian Cadence)",
      langCode: "en-IN",
    },
    kn: {
      label: "ಕನ್ನಡ (Kannada)",
      text: "ನಮಸ್ಕಾರ, ನಾಳೆ ಬೆಳಿಗ್ಗೆ 10:00 ಗಂಟೆಗೆ ನಿಗದಿತ ಕರೆಯ ಬಗ್ಗೆ ನೆನಪಿಸಲು ಕಾಲ್‌ಮೇಟ್ ಎಐ ಕರೆ ಮಾಡುತ್ತಿದೆ.",
      voice: "Kavya (Kannada Native)",
      langCode: "kn-IN",
    },
    hi: {
      label: "हिंदी (Hindi)",
      text: "नमस्ते, कल सुबह 10:00 बजे निर्धारित कॉल की याद दिलाने के लिए कॉलमेट एआई से यह संदेश है।",
      voice: "Aarav (Hindi Native)",
      langCode: "hi-IN",
    },
  };

  const currentDemo = demoMessages[selectedLang];

  const handleToggleSpeech = () => {
    if (typeof window === "undefined") return;
    if (isPlayingDemo) {
      if ("speechSynthesis" in window) window.speechSynthesis.cancel();
      setIsPlayingDemo(false);
      return;
    }
    if ("speechSynthesis" in window) {
      window.speechSynthesis.cancel();
      const utt = new SpeechSynthesisUtterance(currentDemo.text);
      utt.lang = currentDemo.langCode;
      utt.rate = 1.0;
      utt.onend = () => setIsPlayingDemo(false);
      utt.onerror = () => setIsPlayingDemo(false);
      window.speechSynthesis.speak(utt);
      setIsPlayingDemo(true);
    } else {
      setIsPlayingDemo(true);
      setTimeout(() => setIsPlayingDemo(false), 2500);
    }
  };

  const workflowSteps = [
    {
      step: "1",
      title: "AI-Powered Onboarding",
      desc: "Choose Kannada, English, or Hindi and select your preferred AI voice or personal voice.",
      href: "/onboarding",
      icon: Sparkles,
      accent: "bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400",
    },
    {
      step: "2",
      title: "Personal User Dashboard",
      desc: "Track upcoming scheduled calls, launch quick actions, and monitor recent activity.",
      href: "/dashboard",
      icon: PhoneCall,
      accent: "bg-blue-50 text-blue-600 dark:bg-blue-950/60 dark:text-blue-400",
    },
    {
      step: "3",
      title: "Create & Translate Message",
      desc: "Write or rewrite scripts with AI, translate across languages, and preview voice waveforms.",
      href: "/composer",
      icon: Languages,
      accent: "bg-purple-50 text-purple-600 dark:bg-purple-950/60 dark:text-purple-400",
    },
    {
      step: "4",
      title: "Schedule & Call History",
      desc: "Schedule with Asia/Kolkata (IST) support and inspect real call logs, transcripts & summaries.",
      href: "/schedules",
      icon: Calendar,
      accent: "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400",
    },
  ];

  const realWorldFeatures = [
    {
      title: "AI-Powered Message Assistant",
      desc: "Write, translate, or improve your message using AI (Kannada, English, Hindi).",
      badge: "Real-time",
      badgeStyle: "bg-indigo-50 text-indigo-700 border-indigo-200 dark:bg-indigo-950/60 dark:text-indigo-300 dark:border-indigo-800",
      icon: Sparkles,
      iconBg: "bg-indigo-100 text-indigo-600 dark:bg-indigo-950/80 dark:text-indigo-400",
      href: "/composer",
    },
    {
      title: "Voicemail Transcription & Summary",
      desc: "Get text, key points and action items from completed or missed calls.",
      badge: "AI Powered",
      badgeStyle: "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/60 dark:text-emerald-300 dark:border-emerald-800",
      icon: FileText,
      iconBg: "bg-emerald-100 text-emerald-600 dark:bg-emerald-950/80 dark:text-emerald-400",
      href: "/history",
    },
    {
      title: "Recurring & Scheduled Calls",
      desc: "Schedule calls cleanly with duplicate prevention and timezone support.",
      badge: "Automated",
      badgeStyle: "bg-sky-50 text-sky-700 border-sky-200 dark:bg-sky-950/60 dark:text-sky-300 dark:border-sky-800",
      icon: Repeat,
      iconBg: "bg-sky-100 text-sky-600 dark:bg-sky-950/80 dark:text-sky-400",
      href: "/schedules",
    },
    {
      title: "Smart Notifications",
      desc: "Get alerts for call status, upcoming reminders, and message updates.",
      badge: "Push / Email",
      badgeStyle: "bg-rose-50 text-rose-700 border-rose-200 dark:bg-rose-950/60 dark:text-rose-300 dark:border-rose-800",
      icon: Bell,
      iconBg: "bg-rose-100 text-rose-600 dark:bg-rose-950/80 dark:text-rose-400",
      href: "/profile",
    },
    {
      title: "Voice Studio & Custom Audio",
      desc: "Record your own voice notes with live waveform visualization or pick AI voices.",
      badge: "Audio Studio",
      badgeStyle: "bg-amber-50 text-amber-700 border-amber-200 dark:bg-amber-950/60 dark:text-amber-300 dark:border-amber-800",
      icon: Mic,
      iconBg: "bg-amber-100 text-amber-600 dark:bg-amber-950/80 dark:text-amber-400",
      href: "/voices",
    },
    {
      title: "User & Admin Analytics",
      desc: "Track call patterns, completion rates, and real-time operational health.",
      badge: "Live Metrics",
      badgeStyle: "bg-purple-50 text-purple-700 border-purple-200 dark:bg-purple-950/60 dark:text-purple-300 dark:border-purple-800",
      icon: BarChart2,
      iconBg: "bg-purple-100 text-purple-600 dark:bg-purple-950/80 dark:text-purple-400",
      href: "/dashboard",
    },
  ];

  const keyHighlights = [
    { label: "Secure Authentication", sub: "Email / Phone / MFA", icon: Lock },
    { label: "AI Voice & Transcription", sub: "Kannada • English • Hindi", icon: Volume2 },
    { label: "Smart Scheduling", sub: "Time Zone Support (IST)", icon: CalendarDays },
    { label: "Call History & Analytics", sub: "Real-time Updates", icon: History },
    { label: "Role-based Access", sub: "User & Admin Control", icon: Shield },
  ];

  return (
    <div id="top" className="space-y-16 py-4 sm:py-6">
      {/* =========================================================================
          SPLASH HERO SECTION (Matching Screen 1 + Header Banner)
          ========================================================================= */}
      <section className="max-w-6xl mx-auto">
        <div className="rounded-3xl bg-gradient-to-br from-[#0F172A] via-[#1E1B4B] to-[#312E81] text-white p-8 sm:p-12 shadow-xl border border-indigo-500/20 relative overflow-hidden">
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-8 items-center">
            {/* Left: Splash Identity & Primary CTAs */}
            <div className="lg:col-span-7 space-y-6">
              <div className="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-full bg-white/10 border border-white/15 text-xs font-semibold text-indigo-200 backdrop-blur-sm">
                <Sparkles className="w-3.5 h-3.5 text-indigo-300" />
                <span>Smart Calls • Voice Messages • Transcription • AI Assistant</span>
              </div>

              <div className="space-y-3">
                <h1 className="text-3xl sm:text-5xl font-extrabold tracking-tight leading-[1.15]">
                  CallMate AI
                  <span className="block text-xl sm:text-2xl font-semibold text-indigo-200 mt-2">
                    Your Personal AI Call Assistant
                  </span>
                </h1>
                <p className="text-sm sm:text-base text-slate-300 max-w-xl leading-relaxed">
                  Speak • Schedule • Connect — Anytime, Anywhere. Draft polite messages in Kannada, English, or Hindi, choose AI voice or record your own, and schedule automated permitted calls.
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-3 pt-1">
                {user ? (
                  <>
                    <Link
                      href="/dashboard"
                      className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-bold text-slate-900 bg-white hover:bg-indigo-50 shadow-md transition-all hover:scale-[1.02]"
                    >
                      <span>Go to User Dashboard</span>
                      <ArrowRight className="w-4 h-4" />
                    </Link>
                    {isAdmin && (
                      <Link
                        href="/admin"
                        className="inline-flex items-center gap-2 px-5 py-3 rounded-xl text-sm font-semibold text-white bg-indigo-600/80 hover:bg-indigo-600 border border-indigo-400/30 transition-all"
                      >
                        <ShieldCheck className="w-4 h-4" />
                        <span>Open Admin Dashboard</span>
                      </Link>
                    )}
                  </>
                ) : (
                  <>
                    <Link
                      href="/register"
                      className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-bold text-slate-900 bg-white hover:bg-indigo-50 shadow-md transition-all hover:scale-[1.02]"
                    >
                      <span>Get Started</span>
                      <ArrowRight className="w-4 h-4" />
                    </Link>
                    <Link
                      href="/login"
                      className="inline-flex items-center gap-2 px-6 py-3 rounded-xl text-sm font-semibold text-white bg-white/10 hover:bg-white/20 border border-white/20 transition-all"
                    >
                      <span>Already have an account? Login</span>
                    </Link>
                  </>
                )}
              </div>

              <div className="flex flex-wrap items-center gap-5 pt-2 text-xs text-indigo-200">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  Kannada • English • Hindi
                </span>
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 text-emerald-400" />
                  Made for Real People, Powered by AI
                </span>
              </div>
            </div>

            {/* Right: Live Interactive Voice & Message Preview Card (Screen 5 Preview) */}
            <div className="lg:col-span-5">
              <div className="rounded-2xl bg-white/95 dark:bg-slate-900/95 text-slate-900 dark:text-white p-5 shadow-2xl border border-white/20 space-y-4">
                <div className="flex items-center justify-between border-b border-slate-200 dark:border-slate-800 pb-3">
                  <div className="flex items-center gap-2">
                    <div className="w-8 h-8 rounded-xl bg-indigo-600 text-white flex items-center justify-center">
                      <PhoneCall className="w-4 h-4" />
                    </div>
                    <div>
                      <p className="text-xs font-bold">Quick Voice Preview</p>
                      <p className="text-[10px] text-slate-500">{currentDemo.voice}</p>
                    </div>
                  </div>
                  <div className="flex items-center gap-1 bg-slate-100 dark:bg-slate-800 p-1 rounded-lg text-[11px] font-semibold">
                    {(["en", "kn", "hi"] as const).map((lang) => (
                      <button
                        key={lang}
                        type="button"
                        onClick={() => {
                          if (typeof window !== "undefined" && "speechSynthesis" in window) {
                            window.speechSynthesis.cancel();
                          }
                          setIsPlayingDemo(false);
                          setSelectedLang(lang);
                        }}
                        className={`px-2 py-0.5 rounded-md transition-colors ${
                          selectedLang === lang
                            ? "bg-indigo-600 text-white"
                            : "text-slate-600 dark:text-slate-300 hover:text-slate-900"
                        }`}
                      >
                        {lang === "en" ? "EN" : lang === "kn" ? "ಕನ್ನಡ" : "हिंदी"}
                      </button>
                    ))}
                  </div>
                </div>

                <div className="p-3.5 rounded-xl bg-slate-50 dark:bg-slate-800/70 border border-slate-200/80 dark:border-slate-700 text-xs leading-relaxed font-medium text-slate-800 dark:text-slate-200">
                  &ldquo;{currentDemo.text}&rdquo;
                </div>

                <div className="flex items-center justify-between gap-3 p-3 rounded-xl bg-indigo-50 dark:bg-indigo-950/50 border border-indigo-200/70 dark:border-indigo-800/60">
                  <button
                    type="button"
                    onClick={handleToggleSpeech}
                    className="w-10 h-10 rounded-full bg-indigo-600 hover:bg-indigo-700 text-white flex items-center justify-center shadow-sm transition-transform hover:scale-105 shrink-0"
                    aria-label={isPlayingDemo ? "Stop preview" : "Play voice preview"}
                  >
                    {isPlayingDemo ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 fill-white ml-0.5" />}
                  </button>
                  <div className="flex-1 flex items-center gap-1 justify-center h-6">
                    {[28, 52, 80, 42, 90, 60, 35, 76, 54, 88, 46, 68, 34].map((h, i) => (
                      <span
                        key={i}
                        style={{ height: `${isPlayingDemo ? Math.max(25, (h + i * 7) % 100) : h}%` }}
                        className={`w-1 rounded-full transition-all duration-200 ${
                          isPlayingDemo ? "bg-indigo-600 animate-pulse" : "bg-indigo-400/70"
                        }`}
                      />
                    ))}
                  </div>
                  <span className="text-[11px] font-bold text-indigo-700 dark:text-indigo-300 shrink-0">
                    {isPlayingDemo ? "Playing" : "Preview"}
                  </span>
                </div>
              </div>
            </div>
          </div>
        </div>
      </section>

      {/* =========================================================================
          HOW IT WORKS — 4 CLEAN WORKSPACE STEPS (Screens 2, 4, 5, 6, 7)
          ========================================================================= */}
      <section id="how-it-works" className="max-w-6xl mx-auto space-y-6 scroll-mt-24">
        <div className="flex flex-col sm:flex-row sm:items-end justify-between gap-3">
          <div>
            <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
              Simple CallMate AI Workflow
            </h2>
            <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
              From onboarding and message drafting to voice selection, scheduling, and call history.
            </p>
          </div>
          <Link
            href={user ? "/dashboard" : "/login"}
            className="text-xs font-bold text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1"
          >
            <span>Open Workspace</span>
            <ArrowRight className="w-3.5 h-3.5" />
          </Link>
        </div>

        <div className="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-4">
          {workflowSteps.map((item) => {
            const Icon = item.icon;
            return (
              <Link
                key={item.step}
                href={item.href}
                className="glass-card p-5 border border-slate-200/90 dark:border-slate-800 hover:border-indigo-400 transition-all flex flex-col justify-between space-y-4 group"
              >
                <div className="space-y-3">
                  <div className="flex items-center justify-between">
                    <div className={`w-10 h-10 rounded-xl ${item.accent} flex items-center justify-center`}>
                      <Icon className="w-5 h-5" />
                    </div>
                    <span className="text-[11px] font-bold text-slate-400">Step {item.step}</span>
                  </div>
                  <h3 className="text-sm font-bold text-slate-900 dark:text-white group-hover:text-indigo-600 transition-colors">
                    {item.title}
                  </h3>
                  <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                    {item.desc}
                  </p>
                </div>
                <span className="inline-flex items-center gap-1 text-xs font-semibold text-indigo-600 dark:text-indigo-400">
                  <span>Open</span>
                  <ArrowRight className="w-3.5 h-3.5 transition-transform group-hover:translate-x-0.5" />
                </span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* =========================================================================
          NEW FEATURES (REAL-WORLD USE) — Matching Image Section 11
          ========================================================================= */}
      <section id="features" className="max-w-6xl mx-auto space-y-6 scroll-mt-24">
        <div>
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            New Features <span className="text-base font-medium text-slate-500">(Real-World Use)</span>
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Practical, reliable tools built for everyday personal and professional calling.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {realWorldFeatures.map((feat) => {
            const Icon = feat.icon;
            return (
              <Link
                key={feat.title}
                href={feat.href}
                className="glass-card p-5 border border-slate-200/90 dark:border-slate-800 hover:border-indigo-400 transition-all flex items-start justify-between gap-3 group"
              >
                <div className="flex items-start gap-3.5">
                  <div className={`w-10 h-10 rounded-xl ${feat.iconBg} flex items-center justify-center shrink-0`}>
                    <Icon className="w-5 h-5" />
                  </div>
                  <div className="space-y-1">
                    <h3 className="text-sm font-bold text-slate-900 dark:text-white group-hover:text-indigo-600 transition-colors">
                      {feat.title}
                    </h3>
                    <p className="text-xs text-slate-600 dark:text-slate-400 leading-relaxed">
                      {feat.desc}
                    </p>
                  </div>
                </div>
                <span className={`text-[10px] font-bold px-2.5 py-0.5 rounded-full border shrink-0 ${feat.badgeStyle}`}>
                  {feat.badge}
                </span>
              </Link>
            );
          })}
        </div>
      </section>

      {/* =========================================================================
          KEY FEATURES BAR — Matching Bottom Strip of Design Image
          ========================================================================= */}
      <section id="privacy" className="max-w-6xl mx-auto scroll-mt-24">
        <div className="glass-card p-5 sm:p-6 rounded-2xl border border-slate-200/90 dark:border-slate-800">
          <div className="flex flex-col lg:flex-row lg:items-center justify-between gap-5">
            <div className="shrink-0">
              <h3 className="text-base font-extrabold text-slate-900 dark:text-white">Key Features</h3>
              <p className="text-xs text-slate-500">Built for your daily life</p>
            </div>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-5 gap-4 flex-1">
              {keyHighlights.map((item) => {
                const Icon = item.icon;
                return (
                  <div key={item.label} className="flex items-center gap-2.5">
                    <div className="w-9 h-9 rounded-xl bg-indigo-50 dark:bg-indigo-950/60 text-indigo-600 dark:text-indigo-400 flex items-center justify-center shrink-0">
                      <Icon className="w-4 h-4" />
                    </div>
                    <div className="min-w-0">
                      <p className="text-xs font-bold text-slate-900 dark:text-white truncate">{item.label}</p>
                      <p className="text-[10px] text-slate-500 truncate">{item.sub}</p>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>
      </section>

      {/* =========================================================================
          ADMIN DASHBOARD & PLATFORM ADMINISTRATION FOOTER PORTAL
          ========================================================================= */}
      <section id="admin-hub" className="max-w-6xl mx-auto pb-4 scroll-mt-24">
        <div className="glass-card p-6 rounded-2xl border border-indigo-200/80 dark:border-indigo-900/60 bg-indigo-50/40 dark:bg-slate-900/70 flex flex-col md:flex-row items-center justify-between gap-5">
          <div className="flex items-center gap-4">
            <div className="w-11 h-11 rounded-2xl bg-slate-900 dark:bg-indigo-600 text-white flex items-center justify-center shrink-0 shadow-xs">
              <ShieldCheck className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2 flex-wrap">
                <h3 className="text-sm sm:text-base font-bold text-slate-900 dark:text-white">
                  Platform Administration & Admin Dashboard
                </h3>
                <span className="px-2 py-0.5 rounded-full text-[10px] font-bold bg-indigo-100 text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
                  Admin Login & RBAC
                </span>
              </div>
              <p className="text-xs text-slate-600 dark:text-slate-400 mt-0.5">
                Manage users, monitor call statistics, inspect audit logs, and configure system settings.
              </p>
            </div>
          </div>

          <Link
            href="/admin"
            className="w-full md:w-auto inline-flex items-center justify-center gap-2 px-5 py-2.5 rounded-xl text-xs font-bold text-white bg-indigo-600 hover:bg-indigo-700 shadow-xs transition-all shrink-0"
          >
            <ShieldCheck className="w-4 h-4" />
            <span>Open Admin Dashboard</span>
            <ArrowRight className="w-4 h-4" />
          </Link>
        </div>
      </section>
    </div>
  );
}
