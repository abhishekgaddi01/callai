"use client";

import React, { useEffect } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { Brain, Bot } from "lucide-react";
import { useAuth } from "@/lib/auth-context";
import DashboardSidebar from "@/components/DashboardSidebar";
import MemoryManager from "@/components/MemoryManager";

export default function MemoryPage() {
  const { user, isLoading: authLoading } = useAuth();
  const router = useRouter();

  useEffect(() => {
    if (!authLoading && !user) {
      router.push("/login");
    }
  }, [user, authLoading, router]);

  if (authLoading || !user) {
    return (
      <div className="py-24 text-center space-y-3">
        <div className="w-9 h-9 border-4 border-brand-500 border-t-transparent rounded-full animate-spin mx-auto" />
        <p className="text-xs text-slate-500 font-medium">Loading Personal AI Memory...</p>
      </div>
    );
  }

  return (
    <div className="flex flex-col lg:flex-row gap-6">
      <DashboardSidebar />

      <div className="flex-1 min-w-0 space-y-6">
        <div className="glass-card p-5 sm:p-6 rounded-3xl border border-slate-200/90 dark:border-slate-800/80 flex flex-wrap items-center justify-between gap-4">
          <div className="flex items-center gap-3">
            <div className="w-11 h-11 rounded-2xl bg-gradient-to-tr from-indigo-600 to-purple-600 text-white flex items-center justify-center shadow-glow">
              <Brain className="w-6 h-6" />
            </div>
            <div>
              <h1 className="text-xl sm:text-2xl font-extrabold text-slate-900 dark:text-white tracking-tight">
                Personal AI Memory &amp; Preferences
              </h1>
              <p className="text-xs text-slate-500 dark:text-slate-400">
                Review approved memories, customize preferences, and protect call transcript privacy
              </p>
            </div>
          </div>

          <Link
            href="/assistant"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all"
          >
            <Bot className="w-4 h-4" />
            <span>Open AI Assistant</span>
          </Link>
        </div>

        <MemoryManager />
      </div>
    </div>
  );
}
