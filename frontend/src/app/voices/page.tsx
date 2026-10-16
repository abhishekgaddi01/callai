"use client";

import React, { useState, useEffect } from "react";
import {
  Mic,
  Volume2,
  Play,
  Pause,
  Trash2,
  Sparkles,
  Music,
  CheckCircle2,
  Clock,
  HardDrive
} from "lucide-react";
import { api } from "@/lib/api";
import AudioWaveRecorder from "@/components/AudioWaveRecorder";
import EmptyState from "@/components/EmptyState";

export default function VoicesPage() {
  const [voices, setVoices] = useState<any[]>([]);
  const [audioAssets, setAudioAssets] = useState<any[]>([]);
  const [activeVoicePlaying, setActiveVoicePlaying] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);

  useEffect(() => {
    loadVoiceData();
  }, []);

  const loadVoiceData = async () => {
    try {
      const [vList, aList] = await Promise.all([
        api.listVoices().catch(() => []),
        api.listAudioAssets().catch(() => [])
      ]);
      setVoices(vList);
      setAudioAssets(aList);
    } catch (e) {
      console.error(e);
    } finally {
      setIsLoading(false);
    }
  };

  const toggleVoiceSample = (voiceId: string) => {
    if (activeVoicePlaying === voiceId) {
      setActiveVoicePlaying(null);
    } else {
      setActiveVoicePlaying(voiceId);
      // Auto stop after 4 seconds of sample playback
      setTimeout(() => {
        setActiveVoicePlaying(null);
      }, 4000);
    }
  };

  const handleDeleteAsset = async (id: number) => {
    if (!confirm("Are you sure you want to delete this recorded voice asset?")) return;
    try {
      await api.deleteAudio(id);
      loadVoiceData();
    } catch (e: any) {
      alert(e.message || "Failed to delete audio asset");
    }
  };

  return (
    <div className="space-y-8 max-w-5xl mx-auto">
      <div>
        <h1 className="text-2xl sm:text-3xl font-extrabold text-slate-900 dark:text-white tracking-tight flex items-center gap-2.5">
          <Mic className="w-7 h-7 text-brand-500" />
          Voice Studio & Audio Assets
        </h1>
        <p className="text-xs sm:text-sm text-slate-500 dark:text-slate-400 mt-1">
          Record your own voice notes with live waveform analysis or preview native AI speech models.
        </p>
      </div>

      {/* Live Waveform Recorder */}
      <AudioWaveRecorder onRecorded={() => loadVoiceData()} />

      {/* Supported AI Voice Options */}
      <div className="glass-card p-6 space-y-4">
        <div className="flex items-center justify-between pb-2 border-b border-slate-200 dark:border-slate-800">
          <div>
            <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
              <Sparkles className="w-4 h-4 text-brand-500" />
              Supported Indian & Regional AI Voices
            </h3>
            <p className="text-xs text-slate-500">
              Natural speech synthesis calibrated for Indian accents and regional vernaculars.
            </p>
          </div>
        </div>

        <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-4">
          {voices.map((voice) => (
            <div
              key={voice.id}
              className={`p-4 rounded-xl border transition-all ${
                activeVoicePlaying === voice.id
                  ? "border-brand-500 bg-brand-50/50 dark:bg-brand-950/40 shadow-glow"
                  : "border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 hover:border-slate-300"
              }`}
            >
              <div className="flex items-start justify-between gap-2 mb-2">
                <div>
                  <h4 className="text-xs font-bold text-slate-900 dark:text-white">
                    {voice.name}
                  </h4>
                  <span className="text-[10px] uppercase font-bold text-brand-600 dark:text-brand-400">
                    {voice.language} • {voice.gender}
                  </span>
                </div>
                <button
                  onClick={() => toggleVoiceSample(voice.id)}
                  className={`w-8 h-8 rounded-full flex items-center justify-center transition-all ${
                    activeVoicePlaying === voice.id
                      ? "bg-brand-600 text-white animate-pulse"
                      : "bg-slate-100 dark:bg-slate-800 text-slate-600 dark:text-slate-300 hover:bg-brand-100"
                  }`}
                  title="Play Sample"
                >
                  {activeVoicePlaying === voice.id ? (
                    <Pause className="w-3.5 h-3.5" />
                  ) : (
                    <Play className="w-3.5 h-3.5 fill-current ml-0.5" />
                  )}
                </button>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400 leading-relaxed">
                {voice.description}
              </p>
              {activeVoicePlaying === voice.id && (
                <div className="mt-2.5 flex items-center gap-1">
                  <span className="w-1.5 h-3 rounded bg-brand-500 animate-wave-pulse" />
                  <span className="w-1.5 h-4 rounded bg-brand-500 animate-wave-pulse" style={{ animationDelay: "150ms" }} />
                  <span className="w-1.5 h-2 rounded bg-brand-500 animate-wave-pulse" style={{ animationDelay: "300ms" }} />
                  <span className="text-[10px] font-semibold text-brand-600 ml-1.5">Sampling Voice...</span>
                </div>
              )}
            </div>
          ))}
        </div>
      </div>

      {/* User Saved Audio Recordings Library */}
      <div className="glass-card p-6 space-y-4">
        <h3 className="text-sm font-bold text-slate-900 dark:text-white flex items-center gap-2">
          <Music className="w-4 h-4 text-brand-500" />
          Your Voice Recordings Library ({audioAssets.length})
        </h3>

        {audioAssets.length === 0 ? (
          <EmptyState
            icon={Mic}
            title="No personal recordings saved"
            description="Use the microphone recorder above to record custom voice notes for your calls."
          />
        ) : (
          <div className="space-y-2.5">
            {audioAssets.map((asset) => (
              <div
                key={asset.id}
                className="p-3.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 flex items-center justify-between gap-3"
              >
                <div className="space-y-0.5">
                  <p className="text-xs font-bold text-slate-900 dark:text-white flex items-center gap-1.5">
                    <Volume2 className="w-3.5 h-3.5 text-brand-500" />
                    {asset.title}
                  </p>
                  <p className="text-[11px] text-slate-500 flex items-center gap-2">
                    <span className="flex items-center gap-1">
                      <Clock className="w-3 h-3" /> {asset.duration_seconds}s
                    </span>
                    <span>•</span>
                    <span className="flex items-center gap-1">
                      <HardDrive className="w-3 h-3" /> {Math.round(asset.file_size_bytes / 1024)} KB
                    </span>
                    <span>•</span>
                    <span>{new Date(asset.created_at).toLocaleDateString()}</span>
                  </p>
                </div>

                <div className="flex items-center gap-2">
                  <a
                    href={`http://127.0.0.1:8000/api/v1/audio/${asset.id}/file`}
                    target="_blank"
                    rel="noreferrer"
                    className="px-2.5 py-1 rounded-lg text-xs font-semibold text-brand-600 dark:text-brand-400 bg-brand-50 dark:bg-brand-950/60 hover:bg-brand-100"
                  >
                    Play
                  </a>
                  <button
                    onClick={() => handleDeleteAsset(asset.id)}
                    className="p-1.5 rounded-lg text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40"
                    title="Delete Recording"
                  >
                    <Trash2 className="w-4 h-4" />
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}
