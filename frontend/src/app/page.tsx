"use client";

import React, { useState } from "react";
import Link from "next/link";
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
  Check
} from "lucide-react";

export default function LandingPage() {
  const [isPlayingDemo, setIsPlayingDemo] = useState(false);
  const [selectedDemoLang, setSelectedDemoLang] = useState<"en" | "kn" | "hi">("en");

  const demoMessages = {
    en: {
      text: "Hello Priya, this is CallMate AI calling on behalf of Rohan. Reminding you about the design review scheduled for tomorrow at 11:00 AM IST.",
      voice: "Alloy (English - Indian Accent)",
      status: "Call Completed • 38s",
      summary: "Reminder delivered for design review tomorrow at 11:00 AM IST."
    },
    kn: {
      text: "ನಮಸ್ಕಾರ ಸುರೇಶ್ ಅವರೇ, ಇದು ರೋಹನ್ ಅವರ ಪರವಾಗಿ ಕಾಲ್‌ಮೇಟ್ ಎಐ ಕರೆ. ನಾಳೆ ಬೆಳಿಗ್ಗೆ 10:30ಕ್ಕೆ ನಿಗದಿಯಾಗಿರುವ ಯೋಜನಾ ಸಭೆಯ ಬಗ್ಗೆ ನೆನಪಿಸಲು ಕರೆ ಮಾಡಲಾಗಿದೆ.",
      voice: "Kavya (Kannada Native)",
      status: "ಕರೆ ಯಶಸ್ವಿಯಾಗಿದೆ • 42s",
      summary: "ನಾಳೆ ಬೆಳಿಗ್ಗೆ 10:30 ರ ಯೋಜನಾ ಸಭೆಯ ನೆನಪೋಲೆ ತಲುಪಿಸಲಾಗಿದೆ."
    },
    hi: {
      text: "नमस्ते राजेश जी, मैं रोहन की तरफ से कॉलमेट एआई से बात कर रहा हूँ। कल दोपहर 2 बजे की मीटिंग की पुष्टि के लिए यह कॉल किया गया है।",
      voice: "Aarav (Hindi Native)",
      status: "कॉल संपन्न • 35s",
      summary: "कल दोपहर 2 बजे की मीटिंग के लिए पुष्टि संदेश दिया गया।"
    }
  };

  const currentDemo = demoMessages[selectedDemoLang];

  return (
    <div className="space-y-20 py-8">
      {/* Hero Section */}
      <section className="text-center max-w-4xl mx-auto space-y-6">
        <div className="inline-flex items-center gap-2 px-3 py-1.5 rounded-full bg-brand-50 dark:bg-brand-950/60 border border-brand-200 dark:border-brand-800 text-xs font-semibold text-brand-700 dark:text-brand-300">
          <Sparkles className="w-3.5 h-3.5 text-brand-500" />
          <span>India&apos;s First Personal AI Call Assistant</span>
        </div>

        <h1 className="text-4xl sm:text-6xl font-extrabold tracking-tight text-slate-900 dark:text-white leading-[1.15]">
          Never miss a call or reminder. Let{" "}
          <span className="gradient-text">CallMate AI</span> make it for you.
        </h1>

        <p className="text-base sm:text-lg text-slate-600 dark:text-slate-300 max-w-2xl mx-auto leading-relaxed">
          Prepare messages, choose natural Indian voices, schedule automated permitted calls,
          and receive structured transcripts with follow-up action items. Fluent in{" "}
          <strong className="text-brand-600 dark:text-brand-400">Kannada, Hindi, and English</strong>.
        </p>

        <div className="flex flex-wrap items-center justify-center gap-3 pt-2">
          <Link
            href="/register"
            className="flex items-center gap-2 px-6 py-3 rounded-2xl text-sm font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all hover:scale-[1.02]"
          >
            Start Free Pilot
            <ArrowRight className="w-4 h-4" />
          </Link>
          <Link
            href="/login"
            className="px-6 py-3 rounded-2xl text-sm font-semibold text-slate-700 dark:text-slate-200 glass hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
          >
            Log In to Workspace
          </Link>
        </div>
      </section>

      {/* Interactive Demo Card */}
      <section className="max-w-3xl mx-auto">
        <div className="glass-card p-6 sm:p-8 relative overflow-hidden border-2 border-brand-200 dark:border-brand-800/80 shadow-glow-lg">
          <div className="flex items-center justify-between pb-4 border-b border-slate-200 dark:border-slate-800 mb-6">
            <div className="flex items-center gap-2.5">
              <div className="w-3 h-3 rounded-full bg-emerald-500 animate-ping" />
              <span className="text-xs font-bold uppercase tracking-wider text-slate-700 dark:text-slate-300">
                Interactive Assistant Preview
              </span>
            </div>
            {/* Language Switcher */}
            <div className="flex items-center gap-1 p-1 rounded-xl bg-slate-100 dark:bg-slate-800 text-xs font-semibold">
              <button
                onClick={() => setSelectedDemoLang("en")}
                className={`px-2.5 py-1 rounded-lg transition-colors ${
                  selectedDemoLang === "en" ? "bg-white dark:bg-slate-900 shadow-sm text-brand-600" : "text-slate-500"
                }`}
              >
                English
              </button>
              <button
                onClick={() => setSelectedDemoLang("kn")}
                className={`px-2.5 py-1 rounded-lg transition-colors ${
                  selectedDemoLang === "kn" ? "bg-white dark:bg-slate-900 shadow-sm text-brand-600" : "text-slate-500"
                }`}
              >
                ಕನ್ನಡ
              </button>
              <button
                onClick={() => setSelectedDemoLang("hi")}
                className={`px-2.5 py-1 rounded-lg transition-colors ${
                  selectedDemoLang === "hi" ? "bg-white dark:bg-slate-900 shadow-sm text-brand-600" : "text-slate-500"
                }`}
              >
                हिंदी
              </button>
            </div>
          </div>

          <div className="space-y-4">
            <div className="p-4 rounded-xl bg-slate-50 dark:bg-slate-900/60 border border-slate-200 dark:border-slate-800">
              <div className="flex items-center justify-between text-xs text-slate-500 mb-2">
                <span className="font-semibold text-brand-600 dark:text-brand-400">
                  Spoken Call Script
                </span>
                <span>{currentDemo.voice}</span>
              </div>
              <p className="text-sm font-medium text-slate-800 dark:text-slate-200 leading-relaxed">
                &ldquo;{currentDemo.text}&rdquo;
              </p>
            </div>

            <div className="flex flex-wrap items-center justify-between gap-3 p-3.5 rounded-xl bg-brand-50/50 dark:bg-brand-950/40 border border-brand-100 dark:border-brand-900/40">
              <div className="flex items-center gap-3">
                <button
                  onClick={() => setIsPlayingDemo(!isPlayingDemo)}
                  className="w-10 h-10 rounded-full bg-brand-600 text-white flex items-center justify-center hover:bg-brand-500 shadow-glow transition-transform hover:scale-105"
                >
                  {isPlayingDemo ? <Pause className="w-4 h-4" /> : <Play className="w-4 h-4 fill-white" />}
                </button>
                <div>
                  <p className="text-xs font-bold text-slate-900 dark:text-white">
                    {isPlayingDemo ? "Playing Audio Sample..." : "Simulate Call Playback"}
                  </p>
                  <p className="text-[11px] text-slate-500">{currentDemo.status}</p>
                </div>
              </div>
              <span className="text-[11px] font-semibold text-emerald-600 dark:text-emerald-400 px-2.5 py-1 rounded-full bg-emerald-100 dark:bg-emerald-950/60 border border-emerald-200 dark:border-emerald-800">
                Verified Delivery
              </span>
            </div>

            <div className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 text-xs space-y-1">
              <p className="font-bold text-slate-700 dark:text-slate-300 flex items-center gap-1.5">
                <Sparkles className="w-3.5 h-3.5 text-brand-500" /> Auto-Generated Summary:
              </p>
              <p className="text-slate-600 dark:text-slate-400 text-[11px]">
                {currentDemo.summary}
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* Feature Grid */}
      <section className="space-y-10">
        <div className="text-center max-w-xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            Engineered for genuine utility and privacy
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-2">
            No fictional mockups. Real database isolation, telephone carrier adapters, and multilingual speech.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6">
          <div className="glass-card p-6 space-y-3">
            <div className="w-12 h-12 rounded-xl bg-brand-50 dark:bg-brand-950 text-brand-600 flex items-center justify-center">
              <Languages className="w-6 h-6" />
            </div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Multilingual Indian Speech
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              Support for Kannada, Hindi, and Indian English with authentic cadence, polite honorifics, and correct regional formulations.
            </p>
          </div>

          <div className="glass-card p-6 space-y-3">
            <div className="w-12 h-12 rounded-xl bg-indigo-50 dark:bg-indigo-950 text-indigo-600 flex items-center justify-center">
              <Calendar className="w-6 h-6" />
            </div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Durable Scheduled Telephony
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              Enqueued background workers dispatch calls at the precise minute, prevent duplicates, and record genuine carrier statuses.
            </p>
          </div>

          <div className="glass-card p-6 space-y-3">
            <div className="w-12 h-12 rounded-xl bg-emerald-50 dark:bg-emerald-950 text-emerald-600 flex items-center justify-center">
              <ShieldCheck className="w-6 h-6" />
            </div>
            <h3 className="text-base font-bold text-slate-900 dark:text-white">
              Strict User-Data Isolation
            </h3>
            <p className="text-xs text-slate-500 dark:text-slate-400 leading-relaxed">
              Row-level ownership enforcement, encrypted credential storage, and tamper-resistant administrative audit logs.
            </p>
          </div>
        </div>
      </section>

      {/* Pricing / Pilot Tiers */}
      <section className="space-y-8">
        <div className="text-center max-w-xl mx-auto">
          <h2 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight">
            Transparent Pilot Tiers
          </h2>
          <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
            Choose a plan tailored to your personal or professional calling requirements.
          </p>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-6 max-w-5xl mx-auto">
          {/* Starter */}
          <div className="glass-card p-6 space-y-5 flex flex-col justify-between">
            <div className="space-y-3">
              <h4 className="text-base font-bold text-slate-900 dark:text-white">Personal Pilot</h4>
              <div className="text-3xl font-extrabold text-slate-900 dark:text-white">
                ₹0 <span className="text-xs font-normal text-slate-500">/ trial</span>
              </div>
              <p className="text-xs text-slate-500">Ideal for exploring AI voice composition and reminders.</p>
              <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-300 pt-3">
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> 15 Automated Calls</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Kannada, Hindi & English</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Web Waveform Recorder</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> AI Action Item Extraction</li>
              </ul>
            </div>
            <Link
              href="/register"
              className="w-full text-center py-2.5 rounded-xl text-xs font-bold text-slate-700 dark:text-slate-200 glass hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              Get Started Free
            </Link>
          </div>

          {/* Pro */}
          <div className="glass-card p-6 space-y-5 flex flex-col justify-between border-2 border-brand-500 shadow-glow relative">
            <div className="absolute -top-3 left-1/2 -translate-x-1/2 px-3 py-0.5 rounded-full bg-brand-600 text-[10px] font-bold text-white uppercase tracking-wider">
              Most Popular
            </div>
            <div className="space-y-3">
              <h4 className="text-base font-bold text-slate-900 dark:text-white">Professional</h4>
              <div className="text-3xl font-extrabold text-slate-900 dark:text-white">
                ₹999 <span className="text-xs font-normal text-slate-500">/ month</span>
              </div>
              <p className="text-xs text-slate-500">For consultants, doctors, and small business owners.</p>
              <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-300 pt-3">
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> 300 Outbound Calls</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Custom Voice Recordings</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Priority Telephony Routes</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Full Transcripts & Export</li>
              </ul>
            </div>
            <Link
              href="/register"
              className="w-full text-center py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all"
            >
              Start Pro Pilot
            </Link>
          </div>

          {/* Enterprise */}
          <div className="glass-card p-6 space-y-5 flex flex-col justify-between">
            <div className="space-y-3">
              <h4 className="text-base font-bold text-slate-900 dark:text-white">Enterprise</h4>
              <div className="text-3xl font-extrabold text-slate-900 dark:text-white">
                Custom
              </div>
              <p className="text-xs text-slate-500">For healthcare networks and high-volume dispatchers.</p>
              <ul className="space-y-2 text-xs text-slate-600 dark:text-slate-300 pt-3">
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Dedicated Telephony Trunk</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Custom Voice Cloning (with consent)</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> SLA & Compliance Support</li>
                <li className="flex items-center gap-2"><Check className="w-4 h-4 text-emerald-500" /> Audit Log Retention</li>
              </ul>
            </div>
            <Link
              href="/register"
              className="w-full text-center py-2.5 rounded-xl text-xs font-bold text-slate-700 dark:text-slate-200 glass hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
            >
              Contact Sales
            </Link>
          </div>
        </div>
      </section>
    </div>
  );
}
