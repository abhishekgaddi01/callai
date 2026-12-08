"use client";

import React, { useCallback, useEffect, useRef, useState } from "react";
import Link from "next/link";
import {
  Bot,
  Send,
  Plus,
  Trash2,
  Languages,
  Volume2,
  Copy,
  Check,
  Sparkles,
  Brain,
  AlertCircle,
  CheckCircle2,
  MessageSquare,
  History,
  ArrowUpRight,
  RotateCcw,
} from "lucide-react";
import { api } from "@/lib/api";
import type {
  AssistantActionLink,
  AssistantConversation,
  AssistantMessage,
  SuggestedMemoryCandidate,
  SupportedLanguage,
} from "@/types/callmate";

interface AssistantChatProps {
  language: SupportedLanguage;
  onLanguageChange: (lang: SupportedLanguage) => void;
  selectedVoice: string;
  voiceMode?: boolean;
  onSpeakReply?: (text: string, lang: SupportedLanguage) => void;
  pendingVoiceTranscript?: string | null;
  onConsumeVoiceTranscript?: () => void;
}

const QUICK_PROMPTS: Record<SupportedLanguage, string[]> = {
  en: [
    "Check my upcoming scheduled calls",
    "Draft a polite call reminder script",
    "Remember that I prefer morning calls after 9 AM",
  ],
  hi: [
    "मेरी आगामी शेड्यूल कॉल बताएं",
    "एक विनम्र कॉल रिमाइंडर संदेश लिखें",
    "याद रखें मुझे सुबह 9 बजे के बाद कॉल पसंद है",
  ],
  kn: [
    "ನನ್ನ ಮುಂದಿನ ನಿಗದಿತ ಕರೆಗಳನ್ನು ತೋರಿಸಿ",
    "ಕನ್ನಡದಲ್ಲಿ ವಿನಮ್ರ ಕರೆ ಸಂದೇಶ ತಯಾರಿಸಿ",
    "ನೆನಪಿಡಿ ನನಗೆ ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಯ ನಂತರ ಕರೆ ಇಷ್ಟ",
  ],
};

export default function AssistantChat({
  language,
  onLanguageChange,
  selectedVoice,
  voiceMode = false,
  onSpeakReply,
  pendingVoiceTranscript,
  onConsumeVoiceTranscript,
}: AssistantChatProps) {
  const [conversations, setConversations] = useState<AssistantConversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<number | null>(null);
  const [messages, setMessages] = useState<AssistantMessage[]>([]);
  const [inputText, setInputText] = useState("");
  const [isLoadingHistory, setIsLoadingHistory] = useState(true);
  const [isSending, setIsSending] = useState(false);
  const [responseStatus, setResponseStatus] = useState<"ready" | "typing" | "error">("ready");
  const [errorMessage, setErrorMessage] = useState<string | null>(null);
  const [showSidebarMobile, setShowSidebarMobile] = useState(false);
  const [copiedId, setCopiedId] = useState<number | null>(null);

  const [suggestedActions, setSuggestedActions] = useState<AssistantActionLink[]>([]);
  const [memoryDraft, setMemoryDraft] = useState<SuggestedMemoryCandidate | null>(null);
  const [isSavingMemory, setIsSavingMemory] = useState(false);
  const [memoryFeedback, setMemoryFeedback] = useState<string | null>(null);

  const scrollEndRef = useRef<HTMLDivElement | null>(null);

  const loadConversations = useCallback(async (selectId?: number | null) => {
    setIsLoadingHistory(true);
    try {
      const list = await api.listAssistantConversations();
      setConversations(list || []);
      const targetId = selectId ?? (list && list.length > 0 ? list[0].id : null);
      if (targetId) {
        setActiveConversationId(targetId);
        const msgs = await api.getAssistantMessages(targetId);
        setMessages(msgs || []);
      } else {
        setActiveConversationId(null);
        setMessages([]);
      }
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to load assistant history.");
    } finally {
      setIsLoadingHistory(false);
    }
  }, []);

  useEffect(() => {
    loadConversations();
  }, [loadConversations]);

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isSending]);

  const handleSelectConversation = async (conv: AssistantConversation) => {
    setErrorMessage(null);
    setSuggestedActions([]);
    setMemoryDraft(null);
    setActiveConversationId(conv.id);
    setShowSidebarMobile(false);
    try {
      const msgs = await api.getAssistantMessages(conv.id);
      setMessages(msgs || []);
    } catch (err: any) {
      setErrorMessage(err?.message || "Unable to load conversation messages.");
    }
  };

  const handleNewConversation = async () => {
    setErrorMessage(null);
    setSuggestedActions([]);
    setMemoryDraft(null);
    setMemoryFeedback(null);
    try {
      const conv = await api.createAssistantConversation({
        title: "New Assistant Chat",
        language,
      });
      setConversations((prev) => [conv, ...prev]);
      setActiveConversationId(conv.id);
      setMessages([]);
      setShowSidebarMobile(false);
    } catch (err: any) {
      setErrorMessage(err?.message || "Could not start a new conversation.");
    }
  };

  const handleDeleteConversation = async (convId: number, e: React.MouseEvent) => {
    e.stopPropagation();
    try {
      await api.deleteAssistantConversation(convId);
      const remaining = conversations.filter((c) => c.id !== convId);
      setConversations(remaining);
      if (activeConversationId === convId) {
        if (remaining.length > 0) {
          handleSelectConversation(remaining[0]);
        } else {
          setActiveConversationId(null);
          setMessages([]);
        }
      }
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to delete conversation.");
    }
  };

  const sendMessage = useCallback(
    async (rawText: string) => {
      const clean = rawText.trim();
      if (!clean || isSending) return;

      setInputText("");
      setErrorMessage(null);
      setMemoryFeedback(null);
      setIsSending(true);
      setResponseStatus("typing");

      const optimisticUser: AssistantMessage = {
        id: -Date.now(),
        conversation_id: activeConversationId || 0,
        role: "user",
        content: clean,
        language,
        response_status: "completed",
        created_at: new Date().toISOString(),
      };
      setMessages((prev) => [...prev, optimisticUser]);

      try {
        const res = await api.sendAssistantChat({
          conversation_id: activeConversationId ?? undefined,
          message: clean,
          language,
          voice_mode: voiceMode,
          voice_used: selectedVoice,
        });

        setActiveConversationId(res.conversation_id);
        setMessages((prev) => [
          ...prev.filter((m) => m.id !== optimisticUser.id),
          res.user_message,
          res.assistant_message,
        ]);
        setSuggestedActions(res.suggested_actions || []);
        setMemoryDraft(res.suggested_memory || null);
        setResponseStatus("ready");

        // Refresh sidebar thread list silently
        api
          .listAssistantConversations()
          .then((list) => setConversations(list || []))
          .catch(() => {});

        if (onSpeakReply && res.assistant_message?.content) {
          onSpeakReply(res.assistant_message.content, language);
        }
      } catch (err: any) {
        setMessages((prev) => prev.filter((m) => m.id !== optimisticUser.id));
        setInputText(clean);
        setResponseStatus("error");
        setErrorMessage(err?.message || "Assistant could not respond. Please retry.");
      } finally {
        setIsSending(false);
      }
    },
    [activeConversationId, isSending, language, onSpeakReply, selectedVoice, voiceMode]
  );

  useEffect(() => {
    if (pendingVoiceTranscript && pendingVoiceTranscript.trim()) {
      const text = pendingVoiceTranscript;
      if (onConsumeVoiceTranscript) onConsumeVoiceTranscript();
      sendMessage(text);
    }
  }, [pendingVoiceTranscript, onConsumeVoiceTranscript, sendMessage]);

  const handleConfirmSaveMemory = async () => {
    if (!memoryDraft || isSavingMemory) return;
    setIsSavingMemory(true);
    setErrorMessage(null);
    try {
      await api.createMemory({
        category: memoryDraft.category,
        title: memoryDraft.title,
        content: memoryDraft.content,
        language: memoryDraft.language,
        source: "assistant_confirmed",
        explicit_confirmation: true,
      });
      setMemoryFeedback(`Saved "${memoryDraft.title}" to Personal AI Memory.`);
      setMemoryDraft(null);
    } catch (err: any) {
      setErrorMessage(err?.message || "Failed to save memory.");
    } finally {
      setIsSavingMemory(false);
    }
  };

  const handleCopyMessage = (msgId: number, content: string) => {
    navigator.clipboard.writeText(content);
    setCopiedId(msgId);
    setTimeout(() => setCopiedId(null), 1800);
  };

  const statusBadge = {
    ready: { label: "Ready", cls: "bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300" },
    typing: { label: "AI Typing...", cls: "bg-indigo-100 text-indigo-700 dark:bg-indigo-950/60 dark:text-indigo-300 animate-pulse" },
    error: { label: "Response Error", cls: "bg-rose-100 text-rose-700 dark:bg-rose-950/60 dark:text-rose-300" },
  }[responseStatus];

  return (
    <div className="glass-card rounded-3xl border border-slate-200/90 dark:border-slate-800/80 overflow-hidden flex flex-col lg:flex-row min-h-[580px]">
      {/* Conversation History Sidebar */}
      <aside
        aria-label="Assistant Conversation History"
        className={`${
          showSidebarMobile ? "block" : "hidden"
        } lg:block lg:w-64 xl:w-72 border-b lg:border-b-0 lg:border-r border-slate-200/80 dark:border-slate-800/80 bg-slate-50/70 dark:bg-slate-900/50 p-4 space-y-3 shrink-0`}
      >
        <div className="flex items-center justify-between gap-2">
          <h3 className="text-xs font-bold uppercase tracking-wider text-slate-600 dark:text-slate-300 flex items-center gap-1.5">
            <History className="w-3.5 h-3.5 text-brand-500" />
            <span>Conversations</span>
          </h3>
          <button
            type="button"
            onClick={handleNewConversation}
            className="inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-[11px] font-bold text-white bg-brand-600 hover:bg-brand-500 transition-colors"
          >
            <Plus className="w-3.5 h-3.5" />
            <span>New</span>
          </button>
        </div>

        <div className="space-y-1.5 max-h-60 lg:max-h-[460px] overflow-y-auto pr-1">
          {isLoadingHistory ? (
            <div className="space-y-2 py-2">
              <div className="h-12 rounded-xl bg-slate-200/70 dark:bg-slate-800 animate-pulse" />
              <div className="h-12 rounded-xl bg-slate-200/70 dark:bg-slate-800 animate-pulse" />
            </div>
          ) : conversations.length === 0 ? (
            <p className="text-xs text-slate-500 dark:text-slate-400 py-4 text-center">
              No saved chats yet. Start typing below!
            </p>
          ) : (
            conversations.map((conv) => {
              const isActive = conv.id === activeConversationId;
              return (
                <div
                  key={conv.id}
                  onClick={() => handleSelectConversation(conv)}
                  role="button"
                  tabIndex={0}
                  onKeyDown={(e) => {
                    if (e.key === "Enter" || e.key === " ") {
                      e.preventDefault();
                      handleSelectConversation(conv);
                    }
                  }}
                  className={`group p-2.5 rounded-xl border cursor-pointer transition-all flex items-start justify-between gap-2 ${
                    isActive
                      ? "bg-white dark:bg-slate-800 border-brand-400 dark:border-brand-600 shadow-xs"
                      : "bg-transparent border-transparent hover:bg-white/70 dark:hover:bg-slate-800/50"
                  }`}
                >
                  <div className="min-w-0 flex-1">
                    <p className="text-xs font-bold text-slate-900 dark:text-white truncate">{conv.title}</p>
                    <p className="text-[10px] text-slate-500 dark:text-slate-400 truncate mt-0.5">
                      {conv.last_message_preview || "Empty thread"}
                    </p>
                    <div className="flex items-center gap-1.5 mt-1 text-[10px] text-slate-400">
                      <span className="uppercase font-bold text-brand-600 dark:text-brand-400">{conv.language}</span>
                      <span>•</span>
                      <span>{conv.message_count} msgs</span>
                    </div>
                  </div>
                  <button
                    type="button"
                    aria-label={`Delete conversation ${conv.title}`}
                    onClick={(e) => handleDeleteConversation(conv.id, e)}
                    className="p-1 rounded-lg text-slate-400 hover:text-rose-600 hover:bg-rose-50 dark:hover:bg-rose-950/40 opacity-70 group-hover:opacity-100 transition-all"
                  >
                    <Trash2 className="w-3.5 h-3.5" />
                  </button>
                </div>
              );
            })
          )}
        </div>
      </aside>

      {/* Main Chat Window */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Chat Top Header */}
        <div className="px-5 py-3.5 border-b border-slate-200/80 dark:border-slate-800/80 flex flex-wrap items-center justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-tr from-brand-600 to-indigo-600 text-white flex items-center justify-center shadow-sm">
              <Bot className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <h2 className="text-sm font-extrabold text-slate-900 dark:text-white">CallMate AI Assistant</h2>
                <span
                  role="status"
                  aria-live="polite"
                  className={`px-2 py-0.5 rounded-full text-[10px] font-bold ${statusBadge.cls}`}
                >
                  {statusBadge.label}
                </span>
              </div>
              <p className="text-[11px] text-slate-500 dark:text-slate-400">
                Natural-language assistant in English, हिंदी &amp; ಕನ್ನಡ
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2">
            <button
              type="button"
              onClick={() => setShowSidebarMobile(!showSidebarMobile)}
              className="lg:hidden inline-flex items-center gap-1 px-2.5 py-1.5 rounded-xl text-[11px] font-semibold border border-slate-200 dark:border-slate-700 text-slate-700 dark:text-slate-200"
            >
              <MessageSquare className="w-3.5 h-3.5" />
              <span>History ({conversations.length})</span>
            </button>

            <div className="inline-flex items-center gap-1 p-1 rounded-xl bg-slate-100 dark:bg-slate-800 border border-slate-200 dark:border-slate-700">
              <Languages className="w-3.5 h-3.5 text-brand-500 ml-1.5" />
              {(
                [
                  { id: "en", label: "English" },
                  { id: "hi", label: "हिंदी" },
                  { id: "kn", label: "ಕನ್ನಡ" },
                ] as const
              ).map((lang) => (
                <button
                  key={lang.id}
                  type="button"
                  onClick={() => onLanguageChange(lang.id)}
                  className={`px-2.5 py-1 rounded-lg text-[11px] font-bold transition-all ${
                    language === lang.id
                      ? "bg-white dark:bg-slate-900 text-brand-600 dark:text-brand-300 shadow-2xs"
                      : "text-slate-600 dark:text-slate-400 hover:text-slate-900 dark:hover:text-white"
                  }`}
                >
                  {lang.label}
                </button>
              ))}
            </div>
          </div>
        </div>

        {/* Messages Area */}
        <div className="flex-1 p-5 space-y-4 overflow-y-auto max-h-[430px]">
          {messages.length === 0 ? (
            <div className="py-10 text-center space-y-4">
              <div className="w-12 h-12 rounded-2xl bg-brand-50 dark:bg-brand-950/60 text-brand-600 dark:text-brand-400 flex items-center justify-center mx-auto">
                <Sparkles className="w-6 h-6" />
              </div>
              <div className="space-y-1 max-w-md mx-auto">
                <p className="text-sm font-bold text-slate-900 dark:text-white">
                  Ask CallMate AI anything about your calls &amp; messages
                </p>
                <p className="text-xs text-slate-500 dark:text-slate-400">
                  Private call transcripts are never saved to AI memory automatically. You stay in full control.
                </p>
              </div>
              <div className="flex flex-wrap items-center justify-center gap-2 pt-1">
                {QUICK_PROMPTS[language].map((q) => (
                  <button
                    key={q}
                    type="button"
                    onClick={() => sendMessage(q)}
                    className="px-3 py-1.5 rounded-full text-xs font-medium bg-slate-100 dark:bg-slate-800 hover:bg-brand-50 dark:hover:bg-brand-950/50 text-slate-700 dark:text-slate-300 border border-slate-200 dark:border-slate-700 hover:border-brand-300 transition-colors"
                  >
                    {q}
                  </button>
                ))}
              </div>
            </div>
          ) : (
            messages.map((msg) => {
              const isUser = msg.role === "user";
              return (
                <div key={msg.id} className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
                  <div
                    className={`max-w-[85%] sm:max-w-[78%] rounded-2xl px-4 py-3 text-xs sm:text-sm space-y-1.5 ${
                      isUser
                        ? "bg-gradient-to-r from-brand-600 to-indigo-600 text-white rounded-br-sm shadow-sm"
                        : "bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 text-slate-800 dark:text-slate-200 rounded-bl-sm shadow-2xs"
                    }`}
                  >
                    <p className="whitespace-pre-wrap leading-relaxed">{msg.content}</p>
                    <div
                      className={`flex items-center justify-between gap-3 text-[10px] pt-1 ${
                        isUser ? "text-indigo-100" : "text-slate-400"
                      }`}
                    >
                      <span>
                        {new Date(msg.created_at).toLocaleTimeString("en-IN", {
                          hour: "2-digit",
                          minute: "2-digit",
                        })}{" "}
                        • {msg.language.toUpperCase()}
                      </span>
                      {!isUser && (
                        <div className="flex items-center gap-1.5">
                          {onSpeakReply && (
                            <button
                              type="button"
                              onClick={() => onSpeakReply(msg.content, (msg.language as SupportedLanguage) || language)}
                              className="p-1 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400"
                              aria-label="Speak response"
                              title="Speak response"
                            >
                              <Volume2 className="w-3.5 h-3.5" />
                            </button>
                          )}
                          <button
                            type="button"
                            onClick={() => handleCopyMessage(msg.id, msg.content)}
                            className="p-1 rounded-md hover:bg-slate-100 dark:hover:bg-slate-800 text-slate-500 dark:text-slate-400"
                            aria-label="Copy response"
                            title="Copy response"
                          >
                            {copiedId === msg.id ? (
                              <Check className="w-3.5 h-3.5 text-emerald-500" />
                            ) : (
                              <Copy className="w-3.5 h-3.5" />
                            )}
                          </button>
                        </div>
                      )}
                    </div>
                  </div>
                </div>
              );
            })
          )}

          {/* Typing Indicator */}
          {isSending && (
            <div className="flex justify-start" aria-live="polite">
              <div className="px-4 py-3 rounded-2xl rounded-bl-sm bg-white dark:bg-slate-900 border border-slate-200 dark:border-slate-800 flex items-center gap-2 text-xs text-slate-500">
                <span className="flex items-center gap-1">
                  <span className="w-2 h-2 rounded-full bg-brand-500 animate-bounce" />
                  <span className="w-2 h-2 rounded-full bg-brand-500 animate-bounce [animation-delay:150ms]" />
                  <span className="w-2 h-2 rounded-full bg-brand-500 animate-bounce [animation-delay:300ms]" />
                </span>
                <span>CallMate AI is composing response...</span>
              </div>
            </div>
          )}

          <div ref={scrollEndRef} />
        </div>

        {/* Suggested Actions / Memory Confirmation / Feedback */}
        {(suggestedActions.length > 0 || memoryDraft || memoryFeedback || errorMessage) && (
          <div className="px-5 py-2.5 border-t border-slate-200/70 dark:border-slate-800/70 space-y-2 bg-slate-50/50 dark:bg-slate-900/30">
            {suggestedActions.length > 0 && (
              <div className="flex flex-wrap items-center gap-2">
                <span className="text-[11px] font-semibold text-slate-500">Quick Actions:</span>
                {suggestedActions.map((act) => (
                  <Link
                    key={act.href + act.label}
                    href={act.href}
                    className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-[11px] font-bold bg-brand-50 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300 border border-brand-200 dark:border-brand-800 hover:bg-brand-100 transition-colors"
                  >
                    <span>{act.label}</span>
                    <ArrowUpRight className="w-3 h-3" />
                  </Link>
                ))}
              </div>
            )}

            {memoryDraft && (
              <div className="p-3 rounded-xl bg-indigo-50/80 dark:bg-indigo-950/40 border border-indigo-200 dark:border-indigo-800 flex flex-wrap items-center justify-between gap-2 text-xs">
                <div className="flex items-start gap-2 min-w-0 flex-1">
                  <Brain className="w-4 h-4 text-indigo-600 dark:text-indigo-400 shrink-0 mt-0.5" />
                  <div>
                    <p className="font-bold text-indigo-950 dark:text-indigo-200">
                      Save to Personal AI Memory? (Requires your approval)
                    </p>
                    <p className="text-indigo-800 dark:text-indigo-300 text-[11px] mt-0.5">
                      {memoryDraft.content}
                    </p>
                  </div>
                </div>
                <div className="flex items-center gap-2 shrink-0">
                  <button
                    type="button"
                    onClick={() => setMemoryDraft(null)}
                    className="px-2.5 py-1 rounded-lg text-[11px] font-semibold text-slate-600 dark:text-slate-300 hover:bg-white/70 dark:hover:bg-slate-800"
                  >
                    Dismiss
                  </button>
                  <button
                    type="button"
                    disabled={isSavingMemory}
                    onClick={handleConfirmSaveMemory}
                    className="px-3 py-1 rounded-lg text-[11px] font-bold text-white bg-indigo-600 hover:bg-indigo-500 disabled:opacity-50"
                  >
                    {isSavingMemory ? "Saving..." : "Confirm & Save"}
                  </button>
                </div>
              </div>
            )}

            {memoryFeedback && (
              <div className="p-2.5 rounded-xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800 text-xs text-emerald-800 dark:text-emerald-300 flex items-center justify-between gap-2">
                <span className="flex items-center gap-1.5">
                  <CheckCircle2 className="w-4 h-4 shrink-0" />
                  {memoryFeedback}
                </span>
                <Link href="/memory" className="font-bold underline shrink-0">
                  Manage Memory
                </Link>
              </div>
            )}

            {errorMessage && (
              <div
                role="alert"
                className="p-2.5 rounded-xl bg-rose-50 dark:bg-rose-950/40 border border-rose-200 dark:border-rose-800 text-xs text-rose-800 dark:text-rose-300 flex items-center justify-between gap-2"
              >
                <span className="flex items-center gap-1.5">
                  <AlertCircle className="w-4 h-4 shrink-0" />
                  {errorMessage}
                </span>
                {inputText.trim() && (
                  <button
                    type="button"
                    onClick={() => sendMessage(inputText)}
                    className="inline-flex items-center gap-1 font-bold underline shrink-0"
                  >
                    <RotateCcw className="w-3 h-3" />
                    Retry
                  </button>
                )}
              </div>
            )}
          </div>
        )}

        {/* Composer Input Bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage(inputText);
          }}
          className="p-4 border-t border-slate-200/80 dark:border-slate-800/80 flex items-center gap-2.5"
        >
          <input
            type="text"
            aria-label="Message CallMate AI Assistant"
            value={inputText}
            onChange={(e) => setInputText(e.target.value)}
            placeholder={
              language === "kn"
                ? "ಕನ್ನಡದಲ್ಲಿ ಸಂದೇಶ ಅಥವಾ ಪ್ರಶ್ನೆಯನ್ನು ಟೈಪ್ ಮಾಡಿ..."
                : language === "hi"
                ? "हिंदी में संदेश या प्रश्न लिखें..."
                : "Ask CallMate AI in English, Hindi, or Kannada..."
            }
            disabled={isSending}
            className="flex-1 px-4 py-2.5 rounded-xl border border-slate-300 dark:border-slate-700 bg-white/80 dark:bg-slate-900/80 text-sm text-slate-900 dark:text-white placeholder-slate-400 focus:ring-2 focus:ring-brand-500 outline-none disabled:opacity-60"
          />
          <button
            type="submit"
            disabled={isSending || !inputText.trim()}
            aria-label="Send message"
            className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all disabled:opacity-50"
          >
            <Send className="w-4 h-4" />
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
      </div>
    </div>
  );
}
