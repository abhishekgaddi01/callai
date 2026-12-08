"use client";

import React, { useCallback, useEffect, useImperativeHandle, useRef, useState } from "react";
import {
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Square,
  AudioLines,
  AlertCircle,
  CheckCircle2,
  SlidersHorizontal,
  UploadCloud,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  AISpeakingStatus,
  SpeechRecognitionStatus,
  SupportedLanguage,
  VoiceOption,
} from "@/types/callmate";

export interface VoiceAssistantHandle {
  speakText: (text: string, lang?: SupportedLanguage) => void;
  interruptSpeaking: () => void;
}

interface VoiceAssistantPanelProps {
  language: SupportedLanguage;
  onLanguageChange?: (lang: SupportedLanguage) => void;
  selectedVoice: string;
  onVoiceChange: (voiceId: string) => void;
  autoSpeak: boolean;
  onAutoSpeakChange: (enabled: boolean) => void;
  onVoiceTranscript: (transcript: string) => void;
  disabled?: boolean;
}

const LANG_TO_LOCALE: Record<SupportedLanguage, string> = {
  en: "en-IN",
  hi: "hi-IN",
  kn: "kn-IN",
};

const VoiceAssistantPanel = React.forwardRef<VoiceAssistantHandle, VoiceAssistantPanelProps>(
  function VoiceAssistantPanel(
    {
      language,
      onLanguageChange,
      selectedVoice,
      onVoiceChange,
      autoSpeak,
      onAutoSpeakChange,
      onVoiceTranscript,
      disabled = false,
    },
    ref
  ) {
    const [voices, setVoices] = useState<VoiceOption[]>([]);
    const [recognitionStatus, setRecognitionStatus] = useState<SpeechRecognitionStatus>("idle");
    const [speakingStatus, setSpeakingStatus] = useState<AISpeakingStatus>("idle");
    const [liveTranscript, setLiveTranscript] = useState("");
    const [speechRate, setSpeechRate] = useState(1.0);
    const [isSavingClip, setIsSavingClip] = useState(false);
    const [isRecordingClip, setIsRecordingClip] = useState(false);
    const [waveBars, setWaveBars] = useState<number[]>([18, 28, 40, 26, 48, 34, 22, 38, 28, 18]);
    const [feedback, setFeedback] = useState<{ type: "success" | "error"; text: string } | null>(null);

    const recognitionRef = useRef<any>(null);
    const mediaRecorderRef = useRef<MediaRecorder | null>(null);
    const mediaStreamRef = useRef<MediaStream | null>(null);
    const audioChunksRef = useRef<Blob[]>([]);
    const animFrameRef = useRef<number | null>(null);
    const audioCtxRef = useRef<AudioContext | null>(null);

    const interruptSpeaking = useCallback(() => {
      if (typeof window !== "undefined" && "speechSynthesis" in window) {
        window.speechSynthesis.cancel();
      }
      setSpeakingStatus((prev) => (prev === "speaking" ? "interrupted" : "idle"));
    }, []);

    const speakText = useCallback(
      (text: string, overrideLang?: SupportedLanguage) => {
        if (typeof window === "undefined" || !("speechSynthesis" in window) || !text.trim()) {
          return;
        }
        window.speechSynthesis.cancel();
        const activeLang = overrideLang || language;
        const locale = LANG_TO_LOCALE[activeLang] || "en-IN";
        const utterance = new SpeechSynthesisUtterance(text);
        utterance.lang = locale;
        utterance.rate = speechRate;

        const browserVoices = window.speechSynthesis.getVoices();
        const match = browserVoices.find((v) =>
          v.lang.toLowerCase().startsWith(locale.slice(0, 2).toLowerCase())
        );
        if (match) {
          utterance.voice = match;
        }
        if (selectedVoice === "shimmer" || selectedVoice === "kannada_female") {
          utterance.pitch = 1.08;
        } else if (selectedVoice === "echo" || selectedVoice === "hindi_male") {
          utterance.pitch = 0.92;
        }

        utterance.onstart = () => setSpeakingStatus("speaking");
        utterance.onend = () => setSpeakingStatus("idle");
        utterance.onerror = () => setSpeakingStatus("idle");

        setSpeakingStatus("speaking");
        window.speechSynthesis.speak(utterance);
      },
      [language, selectedVoice, speechRate]
    );

    useImperativeHandle(
      ref,
      () => ({
        speakText,
        interruptSpeaking,
      }),
      [speakText, interruptSpeaking]
    );

    useEffect(() => {
      let mounted = true;
      api
        .listVoices()
        .then((list) => {
          if (mounted && Array.isArray(list)) {
            setVoices(list);
          }
        })
        .catch(() => {});

      const SpeechRecognitionCtor =
        typeof window !== "undefined"
          ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
          : null;
      if (!SpeechRecognitionCtor) {
        setRecognitionStatus("unsupported");
      }

      return () => {
        mounted = false;
        if (recognitionRef.current) {
          try {
            recognitionRef.current.stop();
          } catch {}
        }
        if (typeof window !== "undefined" && "speechSynthesis" in window) {
          window.speechSynthesis.cancel();
        }
        if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
        if (mediaStreamRef.current) {
          mediaStreamRef.current.getTracks().forEach((t) => t.stop());
        }
        if (audioCtxRef.current && audioCtxRef.current.state !== "closed") {
          audioCtxRef.current.close().catch(() => {});
        }
      };
    }, []);

    const stopRecognition = () => {
      if (recognitionRef.current) {
        try {
          recognitionRef.current.stop();
        } catch {}
      }
      setRecognitionStatus((prev) => (prev === "unsupported" ? "unsupported" : "idle"));
    };

    const startRecognition = () => {
      setFeedback(null);
      // Barge-in interruption: stop AI speaking immediately when user activates microphone
      interruptSpeaking();

      const SpeechRecognitionCtor =
        typeof window !== "undefined"
          ? (window as any).SpeechRecognition || (window as any).webkitSpeechRecognition
          : null;

      if (!SpeechRecognitionCtor) {
        setRecognitionStatus("unsupported");
        setFeedback({
          type: "error",
          text: "Live browser speech recognition is unavailable here. You can record a voice note or type in chat.",
        });
        return;
      }

      try {
        const recognition = new SpeechRecognitionCtor();
        recognition.lang = LANG_TO_LOCALE[language] || "en-IN";
        recognition.interimResults = true;
        recognition.continuous = false;

        let finalTranscript = "";
        recognition.onstart = () => {
          setLiveTranscript("");
          setRecognitionStatus("listening");
        };

        recognition.onresult = (event: any) => {
          let interim = "";
          for (let i = event.resultIndex; i < event.results.length; i++) {
            const chunk = event.results[i][0]?.transcript || "";
            if (event.results[i].isFinal) {
              finalTranscript += chunk + " ";
            } else {
              interim += chunk;
            }
          }
          setLiveTranscript((finalTranscript + interim).trim());
        };

        recognition.onerror = (event: any) => {
          if (event?.error === "not-allowed" || event?.error === "service-not-allowed") {
            setRecognitionStatus("denied");
            setFeedback({
              type: "error",
              text: "Microphone permission was denied. Allow mic access in your browser settings.",
            });
          } else if (event?.error !== "aborted") {
            setRecognitionStatus("error");
            setFeedback({
              type: "error",
              text: `Speech recognition error: ${event?.error || "unable to transcribe"}`,
            });
          } else {
            setRecognitionStatus("idle");
          }
        };

        recognition.onend = () => {
          const clean = finalTranscript.trim();
          if (clean) {
            setRecognitionStatus("processing");
            onVoiceTranscript(clean);
            setTimeout(() => setRecognitionStatus("idle"), 400);
          } else {
            setRecognitionStatus((prev) =>
              prev === "denied" || prev === "error" || prev === "unsupported" ? prev : "idle"
            );
          }
        };

        recognitionRef.current = recognition;
        recognition.start();
      } catch {
        setRecognitionStatus("error");
        setFeedback({
          type: "error",
          text: "Unable to start microphone recognition.",
        });
      }
    };

    const toggleAudioClipCapture = async () => {
      if (isRecordingClip && mediaRecorderRef.current) {
        mediaRecorderRef.current.stop();
        setIsRecordingClip(false);
        return;
      }

      setFeedback(null);
      interruptSpeaking();
      audioChunksRef.current = [];
      try {
        const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
        mediaStreamRef.current = stream;
        const recorder = new MediaRecorder(stream);
        mediaRecorderRef.current = recorder;

        const AudioCtx = window.AudioContext || (window as any).webkitAudioContext;
        const ctx = new AudioCtx();
        audioCtxRef.current = ctx;
        const source = ctx.createMediaStreamSource(stream);
        const analyser = ctx.createAnalyser();
        analyser.fftSize = 32;
        source.connect(analyser);
        const bins = new Uint8Array(analyser.frequencyBinCount);

        const drawBars = () => {
          if (!mediaRecorderRef.current || mediaRecorderRef.current.state !== "recording") return;
          analyser.getByteFrequencyData(bins);
          setWaveBars(
            Array.from(bins.slice(0, 10)).map((v) => Math.max(12, Math.min(56, Math.round((v / 255) * 56))))
          );
          animFrameRef.current = requestAnimationFrame(drawBars);
        };

        recorder.ondataavailable = (ev) => {
          if (ev.data && ev.data.size > 0) audioChunksRef.current.push(ev.data);
        };

        recorder.onstop = async () => {
          if (animFrameRef.current) cancelAnimationFrame(animFrameRef.current);
          stream.getTracks().forEach((t) => t.stop());
          if (ctx.state !== "closed") ctx.close().catch(() => {});

          const blob = new Blob(audioChunksRef.current, { type: "audio/webm" });
          if (blob.size === 0) return;

          setIsSavingClip(true);
          try {
            const fd = new FormData();
            fd.append("file", blob, "voice_assistant_note.webm");
            fd.append("title", `Assistant Voice Note (${language.toUpperCase()})`);
            fd.append("is_user_recording", "true");
            const asset = await api.uploadAudio(fd);
            setFeedback({
              type: "success",
              text: `Saved voice clip "${asset.title}" to Voice Studio.`,
            });
          } catch (err: any) {
            setFeedback({
              type: "error",
              text: err?.message || "Failed to save voice note to speech API.",
            });
          } finally {
            setIsSavingClip(false);
          }
        };

        recorder.start(250);
        setIsRecordingClip(true);
        drawBars();
      } catch {
        setFeedback({
          type: "error",
          text: "Microphone permission is required to record audio notes.",
        });
      }
    };

    const recognitionBadge = {
      idle: { label: "Mic Ready", cls: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300" },
      listening: { label: "Listening...", cls: "bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300 animate-pulse" },
      processing: { label: "Processing Speech", cls: "bg-indigo-100 text-indigo-700 dark:bg-indigo-950/70 dark:text-indigo-300" },
      denied: { label: "Mic Denied", cls: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300" },
      unsupported: { label: "Speech API Unavailable", cls: "bg-slate-100 text-slate-500 dark:bg-slate-800 dark:text-slate-400" },
      error: { label: "Mic Error", cls: "bg-rose-100 text-rose-700 dark:bg-rose-950/70 dark:text-rose-300" },
    }[recognitionStatus];

    const speakingBadge = {
      idle: { label: "AI Silent", cls: "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300" },
      speaking: { label: "AI Speaking...", cls: "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/70 dark:text-emerald-300 animate-pulse" },
      interrupted: { label: "Interrupted", cls: "bg-amber-100 text-amber-800 dark:bg-amber-950/70 dark:text-amber-300" },
    }[speakingStatus];

    return (
      <section
        aria-label="Voice Assistant Controls"
        className="glass-card p-5 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 space-y-4"
      >
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-indigo-600 to-brand-500 text-white flex items-center justify-center shadow-sm">
              <AudioLines className="w-4 h-4" />
            </div>
            <div>
              <h2 className="text-sm font-bold text-slate-900 dark:text-white">Voice Assistant</h2>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Live speech recognition &amp; voice interruption
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={() => onAutoSpeakChange(!autoSpeak)}
            aria-pressed={autoSpeak}
            aria-label={autoSpeak ? "Disable auto-speak replies" : "Enable auto-speak replies"}
            className={`inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-xl text-[11px] font-bold border transition-colors ${
              autoSpeak
                ? "bg-emerald-50 text-emerald-700 border-emerald-200 dark:bg-emerald-950/50 dark:text-emerald-300 dark:border-emerald-800"
                : "bg-slate-100 text-slate-600 border-slate-200 dark:bg-slate-800 dark:text-slate-400 dark:border-slate-700"
            }`}
          >
            {autoSpeak ? <Volume2 className="w-3.5 h-3.5" /> : <VolumeX className="w-3.5 h-3.5" />}
            <span>{autoSpeak ? "Auto-Speak On" : "Auto-Speak Off"}</span>
          </button>
        </div>

        {/* Status Indicators */}
        <div className="flex flex-wrap items-center gap-2">
          <span
            role="status"
            aria-live="polite"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold ${recognitionBadge.cls}`}
          >
            <Mic className="w-3 h-3" />
            {recognitionBadge.label}
          </span>
          <span
            role="status"
            aria-live="polite"
            className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-[11px] font-bold ${speakingBadge.cls}`}
          >
            <Volume2 className="w-3 h-3" />
            {speakingBadge.label}
          </span>
        </div>

        {/* Interactive Mic & Interruption Box */}
        <div className="p-4 rounded-2xl bg-slate-950 text-white border border-slate-800 space-y-3">
          <div className="h-14 flex items-center justify-center gap-1.5" aria-hidden="true">
            {waveBars.map((h, i) => (
              <span
                key={i}
                style={{
                  height:
                    recognitionStatus === "listening" || speakingStatus === "speaking" || isRecordingClip
                      ? `${h}px`
                      : "10px",
                }}
                className={`w-1.5 rounded-full transition-all duration-150 ${
                  recognitionStatus === "listening" || isRecordingClip
                    ? "bg-rose-400 animate-pulse"
                    : speakingStatus === "speaking"
                    ? "bg-emerald-400 animate-pulse"
                    : "bg-slate-700"
                }`}
              />
            ))}
          </div>

          {liveTranscript ? (
            <p className="text-xs text-slate-200 bg-slate-900/90 border border-slate-800 rounded-xl px-3 py-2">
              <span className="text-slate-400 font-semibold mr-1">Heard:</span>
              {liveTranscript}
            </p>
          ) : (
            <p className="text-[11px] text-slate-400 text-center">
              {recognitionStatus === "listening"
                ? `Speak clearly in ${language === "kn" ? "Kannada" : language === "hi" ? "Hindi" : "English"}...`
                : "Tap Start Mic to speak, or Interrupt to stop AI playback immediately."}
            </p>
          )}

          <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
            {recognitionStatus === "listening" ? (
              <button
                type="button"
                onClick={stopRecognition}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-rose-600 hover:bg-rose-500 text-white shadow-sm transition-all"
              >
                <MicOff className="w-4 h-4" />
                <span>Stop Listening</span>
              </button>
            ) : (
              <button
                type="button"
                disabled={disabled}
                onClick={startRecognition}
                className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-bold bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 text-white shadow-glow transition-all disabled:opacity-50"
              >
                <Mic className="w-4 h-4" />
                <span>Start Mic</span>
              </button>
            )}

            <button
              type="button"
              onClick={interruptSpeaking}
              disabled={speakingStatus !== "speaking"}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold bg-amber-500/20 hover:bg-amber-500/30 text-amber-300 border border-amber-500/40 disabled:opacity-40 transition-colors"
            >
              <Square className="w-3.5 h-3.5 fill-current" />
              <span>Interrupt AI</span>
            </button>

            <button
              type="button"
              onClick={toggleAudioClipCapture}
              disabled={isSavingClip}
              className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 border border-slate-700 transition-colors disabled:opacity-50"
              title="Record & save audio note to backend speech library"
            >
              <UploadCloud className="w-3.5 h-3.5 text-brand-400" />
              <span>{isSavingClip ? "Saving..." : isRecordingClip ? "Save Clip" : "Save Voice Note"}</span>
            </button>
          </div>
        </div>

        {/* Voice Profile & Speech Controls */}
        <div className="space-y-3 pt-1">
          <div className="flex items-center gap-1.5 text-[11px] font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400">
            <SlidersHorizontal className="w-3.5 h-3.5 text-brand-500" />
            <span>Speech API &amp; Playback Settings</span>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div>
              <label
                htmlFor="voice-profile-select"
                className="block text-[11px] font-semibold text-slate-600 dark:text-slate-300 mb-1"
              >
                AI Voice Profile
              </label>
              <select
                id="voice-profile-select"
                value={selectedVoice}
                onChange={(e) => onVoiceChange(e.target.value)}
                className="w-full px-3 py-2 rounded-xl border border-slate-200 dark:border-slate-700 bg-white dark:bg-slate-900 text-xs text-slate-800 dark:text-slate-200 outline-none focus:ring-2 focus:ring-brand-500"
              >
                {voices.length > 0 ? (
                  voices.map((v) => (
                    <option key={v.id} value={v.id}>
                      {v.name} ({v.language})
                    </option>
                  ))
                ) : (
                  <option value={selectedVoice}>{selectedVoice}</option>
                )}
              </select>
            </div>

            <div>
              <label
                htmlFor="voice-rate-range"
                className="flex items-center justify-between text-[11px] font-semibold text-slate-600 dark:text-slate-300 mb-1"
              >
                <span>Speech Speed</span>
                <span className="font-mono text-brand-600 dark:text-brand-400">{speechRate.toFixed(1)}x</span>
              </label>
              <input
                id="voice-rate-range"
                type="range"
                min="0.8"
                max="1.4"
                step="0.1"
                value={speechRate}
                onChange={(e) => setSpeechRate(parseFloat(e.target.value))}
                className="w-full accent-brand-600 cursor-pointer mt-1.5"
              />
            </div>
          </div>

          {onLanguageChange && (
            <div className="flex items-center gap-2 pt-1">
              <span className="text-[11px] font-semibold text-slate-500 dark:text-slate-400">Mic Language:</span>
              {(
                [
                  { id: "en", label: "EN" },
                  { id: "hi", label: "HI" },
                  { id: "kn", label: "KN" },
                ] as const
              ).map((item) => (
                <button
                  key={item.id}
                  type="button"
                  onClick={() => onLanguageChange(item.id)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition-colors ${
                    language === item.id
                      ? "bg-brand-600 text-white"
                      : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-slate-200 dark:hover:bg-slate-700"
                  }`}
                >
                  {item.label}
                </button>
              ))}
            </div>
          )}
        </div>

        {feedback && (
          <div
            role="status"
            className={`p-3 rounded-xl text-xs flex items-start gap-2 ${
              feedback.type === "success"
                ? "bg-emerald-50 text-emerald-800 border border-emerald-200 dark:bg-emerald-950/40 dark:text-emerald-300 dark:border-emerald-900"
                : "bg-rose-50 text-rose-800 border border-rose-200 dark:bg-rose-950/40 dark:text-rose-300 dark:border-rose-900"
            }`}
          >
            {feedback.type === "success" ? (
              <CheckCircle2 className="w-4 h-4 shrink-0 mt-0.5" />
            ) : (
              <AlertCircle className="w-4 h-4 shrink-0 mt-0.5" />
            )}
            <span>{feedback.text}</span>
          </div>
        )}
      </section>
    );
  }
);

export default VoiceAssistantPanel;
