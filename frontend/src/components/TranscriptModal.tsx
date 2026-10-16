"use client";

import React from "react";
import { X, FileText, CheckSquare, Sparkles, Clock, Phone } from "lucide-react";

interface TranscriptModalProps {
  callLog: any | null;
  onClose: () => void;
}

export default function TranscriptModal({ callLog, onClose }: TranscriptModalProps) {
  if (!callLog) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-slate-950/60 backdrop-blur-sm animate-in fade-in">
      <div className="glass-card max-w-2xl w-full max-h-[85vh] overflow-y-auto p-6 relative border border-slate-200 dark:border-slate-800 shadow-2xl">
        <button
          onClick={onClose}
          className="absolute top-4 right-4 p-1.5 rounded-lg text-slate-400 hover:text-slate-700 dark:hover:text-white hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
        >
          <X className="w-5 h-5" />
        </button>

        <div className="flex items-center gap-3 mb-5 pb-4 border-b border-slate-200 dark:border-slate-800">
          <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-brand-600 to-blue-500 text-white flex items-center justify-center">
            <FileText className="w-5 h-5" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-slate-900 dark:text-white">
              Call Transcript & Summary
            </h3>
            <div className="flex items-center gap-3 text-xs text-slate-500 dark:text-slate-400 mt-0.5">
              <span className="flex items-center gap-1">
                <Phone className="w-3.5 h-3.5 text-brand-500" />
                {callLog.recipient_phone}
              </span>
              <span>•</span>
              <span className="flex items-center gap-1">
                <Clock className="w-3.5 h-3.5" />
                {callLog.duration_seconds}s
              </span>
            </div>
          </div>
        </div>

        {/* Executive Summary */}
        <div className="mb-6 p-4 rounded-xl bg-brand-50/70 dark:bg-brand-950/40 border border-brand-100 dark:border-brand-900/50">
          <h4 className="text-xs font-bold uppercase tracking-wider text-brand-700 dark:text-brand-300 flex items-center gap-1.5 mb-2">
            <Sparkles className="w-4 h-4 text-brand-500" />
            AI Executive Summary
          </h4>
          <p className="text-sm text-slate-700 dark:text-slate-200 leading-relaxed">
            {callLog.summary || "No automated summary generated for this call."}
          </p>
        </div>

        {/* Full Transcript */}
        <div className="mb-6">
          <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 mb-2.5">
            Full Audio Dialogue
          </h4>
          <div className="p-4 rounded-xl bg-slate-100/70 dark:bg-slate-900/70 border border-slate-200 dark:border-slate-800 text-sm text-slate-800 dark:text-slate-200 font-mono leading-relaxed whitespace-pre-wrap">
            {callLog.transcript || "Conversation transcript could not be captured or is unavailable."}
          </div>
        </div>

        {/* Action Items */}
        {callLog.action_items && (
          <div>
            <h4 className="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-slate-400 flex items-center gap-1.5 mb-2.5">
              <CheckSquare className="w-4 h-4 text-emerald-500" />
              Follow-up Action Items
            </h4>
            <div className="p-3 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/50 dark:bg-slate-900/40 text-xs text-slate-700 dark:text-slate-300">
              {callLog.action_items}
            </div>
          </div>
        )}

        <div className="mt-6 pt-4 border-t border-slate-200 dark:border-slate-800 text-right">
          <button
            onClick={onClose}
            className="px-4 py-2 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 border border-slate-200 dark:border-slate-700"
          >
            Close
          </button>
        </div>
      </div>
    </div>
  );
}
