"use client";

import React, { useCallback, useEffect, useState } from "react";

const INTRO_SESSION_KEY = "callmate_ai_intro_seen_v1";
const INTRO_DURATION_MS = 2000;
const INTERACTION_UNLOCK_MS = 1700;

interface ParticleSpec {
  id: number;
  startX: string;
  startY: string;
  midX: string;
  midY: string;
  sizePx: number;
  color: string;
  delayMs: number;
}

const PARTICLES: ParticleSpec[] = Array.from({ length: 16 }, (_, idx) => {
  const angle = (idx / 16) * Math.PI * 2;
  const outerR = idx % 2 === 0 ? 155 : 115;
  const midR = idx % 2 === 0 ? 120 : 86;
  const palette = ["#38bdf8", "#22d3ee", "#818cf8", "#a855f7"];
  return {
    id: idx,
    startX: `${Math.round(Math.cos(angle) * outerR)}px`,
    startY: `${Math.round(Math.sin(angle) * outerR)}px`,
    midX: `${Math.round(Math.cos(angle) * midR)}px`,
    midY: `${Math.round(Math.sin(angle) * midR)}px`,
    sizePx: idx % 3 === 0 ? 4 : 3,
    color: palette[idx % palette.length],
    delayMs: (idx % 4) * 28,
  };
});

const WAVE_BARS = [
  { h: 18, delay: 0 },
  { h: 30, delay: 35 },
  { h: 46, delay: 70 },
  { h: 64, delay: 105 },
  { h: 42, delay: 140 },
  { h: 74, delay: 175 },
  { h: 56, delay: 210 },
  { h: 72, delay: 245 },
  { h: 40, delay: 280 },
  { h: 60, delay: 315 },
  { h: 42, delay: 350 },
  { h: 26, delay: 385 },
  { h: 16, delay: 420 },
];

export default function CinematicIntro() {
  const [visible, setVisible] = useState(false);
  const [unlockClicks, setUnlockClicks] = useState(false);

  const dismiss = useCallback(() => {
    try {
      sessionStorage.setItem(INTRO_SESSION_KEY, "1");
    } catch {
      // Ignore storage access restrictions
    }
    setVisible(false);
  }, []);

  useEffect(() => {
    if (typeof window === "undefined") return;

    const prefersReducedMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    const forcePreview = window.location.search.includes("intro=1");

    let alreadySeen = false;
    try {
      alreadySeen = sessionStorage.getItem(INTRO_SESSION_KEY) === "1";
    } catch {
      alreadySeen = false;
    }

    if (prefersReducedMotion || (alreadySeen && !forcePreview)) {
      return;
    }

    try {
      sessionStorage.setItem(INTRO_SESSION_KEY, "1");
    } catch {
      // Ignore storage write restriction
    }

    setVisible(true);

    const unlockTimer = window.setTimeout(() => {
      setUnlockClicks(true);
    }, INTERACTION_UNLOCK_MS);

    const endTimer = window.setTimeout(() => {
      setVisible(false);
    }, INTRO_DURATION_MS);

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        dismiss();
      }
    };
    window.addEventListener("keydown", handleKeyDown);

    return () => {
      window.clearTimeout(unlockTimer);
      window.clearTimeout(endTimer);
      window.removeEventListener("keydown", handleKeyDown);
    };
  }, [dismiss]);

  if (!visible) return null;

  return (
    <div
      id="callmate-cinematic-intro"
      role="dialog"
      aria-modal="false"
      aria-label="CallMate AI product intro"
      className={`cm-intro-stage fixed inset-0 z-[9999] overflow-hidden bg-[#010206] flex items-center justify-center select-none ${
        unlockClicks ? "pointer-events-none" : "pointer-events-auto"
      }`}
    >
      {/* Subtle atmospheric black & deep radial neural field */}
      <div
        aria-hidden="true"
        className="absolute inset-0 bg-[radial-gradient(circle_at_50%_46%,rgba(14,165,233,0.12)_0%,rgba(99,102,241,0.08)_26%,rgba(1,2,6,1)_68%)]"
      />

      {/* 0.0 - 0.5s: Central Electric-Blue Singularity, Energy Pulse & Sound-Wave Rings */}
      <div
        aria-hidden="true"
        className="cm-singularity absolute left-1/2 top-1/2 w-3.5 h-3.5 rounded-full bg-cyan-200 shadow-[0_0_24px_8px_rgba(56,189,248,0.95),0_0_60px_18px_rgba(99,102,241,0.75)]"
      />
      <div
        aria-hidden="true"
        className="cm-energy-pulse absolute left-1/2 top-1/2 w-44 h-44 sm:w-56 sm:h-56 rounded-full border-2 border-cyan-400/80 shadow-[0_0_45px_rgba(56,189,248,0.65),inset_0_0_32px_rgba(139,92,246,0.5)]"
      />
      <div
        aria-hidden="true"
        className="cm-sound-ring-1 absolute left-1/2 top-1/2 w-56 h-56 sm:w-72 sm:h-72 rounded-full border border-blue-400/55 shadow-[0_0_30px_rgba(59,130,246,0.45)]"
      />
      <div
        aria-hidden="true"
        className="cm-sound-ring-2 absolute left-1/2 top-1/2 w-56 h-56 sm:w-72 sm:h-72 rounded-full border border-violet-400/50 shadow-[0_0_28px_rgba(168,85,247,0.45)]"
      />

      {/* Volumetric electric-blue & violet core glow */}
      <div
        aria-hidden="true"
        className="cm-aura absolute left-1/2 top-1/2 w-72 h-72 sm:w-96 sm:h-96 rounded-full bg-[radial-gradient(circle,rgba(56,189,248,0.34)_0%,rgba(99,102,241,0.22)_38%,rgba(168,85,247,0.12)_58%,transparent_75%)]"
      />

      {/* Converging digital energy particles */}
      <div aria-hidden="true" className="absolute left-1/2 top-1/2 w-0 h-0">
        {PARTICLES.map((p) => (
          <span
            key={p.id}
            style={
              {
                width: `${p.sizePx}px`,
                height: `${p.sizePx}px`,
                backgroundColor: p.color,
                boxShadow: `0 0 10px ${p.color}`,
                marginLeft: `-${p.sizePx / 2}px`,
                marginTop: `-${p.sizePx / 2}px`,
                "--px-start": p.startX,
                "--py-start": p.startY,
                "--px-mid": p.midX,
                "--py-mid": p.midY,
                "--p-delay": `${p.delayMs}ms`,
              } as React.CSSProperties
            }
            className="cm-particle absolute top-0 left-0 rounded-full"
          />
        ))}
      </div>

      {/* Centered Composition: Logo + Sound-Wave + Brand Typography */}
      <div className="relative z-10 flex flex-col items-center justify-center px-6 text-center">
        {/* Emblem Wrapper with AI Sound Wave */}
        <div className="relative flex items-center justify-center">
          {/* AI-inspired acoustic waveform traveling through the emblem (0.5 - 1.3s) */}
          <div
            aria-hidden="true"
            className="cm-wave-sweep pointer-events-none absolute left-1/2 top-1/2 -translate-y-1/2 flex items-center justify-center gap-1 sm:gap-1.5"
          >
            {WAVE_BARS.map((bar, idx) => (
              <span
                key={idx}
                style={
                  {
                    height: `${bar.h}px`,
                    "--w-delay": `${bar.delay}ms`,
                  } as React.CSSProperties
                }
                className="cm-wave-bar w-1 sm:w-1.5 rounded-full bg-gradient-to-t from-violet-500 via-blue-400 to-cyan-300 shadow-[0_0_12px_rgba(34,211,238,0.8)]"
              />
            ))}
          </div>

          {/* CALLMATE AI Logo Badge (faithful geometry to app/icon.svg) */}
          <div className="cm-logo-core relative w-20 h-20 sm:w-24 sm:h-24 rounded-[22px] sm:rounded-[26px] p-[1.5px] bg-gradient-to-br from-cyan-300 via-blue-500 to-violet-500 shadow-[0_0_38px_rgba(56,189,248,0.55),0_0_72px_rgba(139,92,246,0.35)]">
            <div className="relative w-full h-full rounded-[20.5px] sm:rounded-[24.5px] overflow-hidden bg-gradient-to-br from-[#0f172a] via-[#1e1b4b] to-[#0b132b] flex items-center justify-center">
              {/* Subtle inner circuit glow */}
              <div className="absolute inset-0 bg-[radial-gradient(circle_at_30%_25%,rgba(56,189,248,0.28),transparent_60%)]" />
              <svg
                viewBox="0 0 32 32"
                className="relative z-10 w-11 h-11 sm:w-14 sm:h-14 drop-shadow-[0_0_12px_rgba(56,189,248,0.8)]"
                aria-hidden="true"
              >
                <defs>
                  <linearGradient id="cmIntroGlyph" x1="0%" y1="0%" x2="100%" y2="100%">
                    <stop offset="0%" stopColor="#ffffff" />
                    <stop offset="55%" stopColor="#e0f2fe" />
                    <stop offset="100%" stopColor="#a5f3fc" />
                  </linearGradient>
                </defs>
                <path
                  d="M10 11a2 2 0 0 1 2-2h1.5a1 1 0 0 1 .95.68l.8 2.4a1 1 0 0 1-.25 1.05l-1.1 1.1a10.5 10.5 0 0 0 4.87 4.87l1.1-1.1a1 1 0 0 1 1.05-.25l2.4.8a1 1 0 0 1 .68.95V21a2 2 0 0 1-2 2A12 12 0 0 1 9 10z"
                  fill="url(#cmIntroGlyph)"
                />
              </svg>

              {/* Diagonal cinematic specular light sweep */}
              <div
                aria-hidden="true"
                className="cm-sheen pointer-events-none absolute inset-y-0 left-0 w-1/2 bg-gradient-to-r from-transparent via-white/70 to-transparent"
              />
            </div>
          </div>
        </div>

        {/* 1.3 - 2.0s: Wordmark & Tagline */}
        <h1 className="cm-brand-title mt-6 sm:mt-7 text-2xl sm:text-4xl font-extrabold tracking-[0.26em] sm:tracking-[0.32em] bg-clip-text text-transparent bg-gradient-to-r from-white via-cyan-100 to-violet-200 drop-shadow-[0_0_24px_rgba(56,189,248,0.45)] pl-[0.26em] sm:pl-[0.32em]">
          CALLMATE AI
        </h1>
        <p className="cm-tagline mt-2.5 text-xs sm:text-sm font-medium tracking-[0.16em] sm:tracking-[0.2em] text-cyan-200/85">
          Your Voice. Your Time. Your AI.
        </p>
      </div>

      {/* Skip Intro Button (always reachable on desktop & mobile, hides cleanly during unlock fade) */}
      {!unlockClicks && (
        <button
          type="button"
          onClick={dismiss}
          aria-label="Skip Intro"
          className="fixed bottom-5 right-5 sm:bottom-7 sm:right-7 z-20 rounded-full border border-white/15 bg-white/5 px-3.5 py-1.5 text-[11px] sm:text-xs font-medium tracking-wide text-slate-300 backdrop-blur-md transition-colors hover:border-cyan-400/60 hover:bg-cyan-500/10 hover:text-white focus:outline-none focus-visible:ring-2 focus-visible:ring-cyan-400"
        >
          Skip Intro
        </button>
      )}
    </div>
  );
}
