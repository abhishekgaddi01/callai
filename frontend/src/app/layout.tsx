import type { Metadata } from "next";
import Link from "next/link";
import { ShieldCheck } from "lucide-react";
import "./globals.css";
import { AuthProvider } from "@/lib/auth-context";
import Navbar from "@/components/Navbar";
import NotificationToast from "@/components/NotificationToast";

export const metadata: Metadata = {
  title: "CallMate AI — Your Personal AI Call Assistant for India",
  description:
    "Prepare voice messages, select natural AI voices, schedule automated permitted calls, and review call transcripts in Kannada, Hindi, and English.",
  icons: {
    icon: "/icon.svg",
    shortcut: "/favicon.ico",
  },
};

export default function RootLayout({
  children,
}: Readonly<{
  children: React.ReactNode;
}>) {
  return (
    <html lang="en" suppressHydrationWarning>
      <body className="min-h-screen flex flex-col bg-slate-50 dark:bg-[#090d16] text-slate-900 dark:text-slate-100 antialiased">
        <AuthProvider>
          <Navbar />
          <NotificationToast />
          <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-6">
            {children}
          </main>
          <footer className="border-t border-slate-200/80 dark:border-slate-800/80 py-8 text-xs text-slate-500 dark:text-slate-400 bg-white/40 dark:bg-slate-950/40">
            <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 flex flex-col md:flex-row items-center justify-between gap-4">
              <div className="flex items-center gap-2">
                <span className="font-bold text-slate-900 dark:text-white">CallMate AI</span>
                <span className="text-slate-400">—</span>
                <span>Your Personal AI Call Assistant</span>
              </div>
              <nav aria-label="Footer Navigation" className="flex flex-wrap items-center justify-center gap-x-4 gap-y-2 text-[12px]">
                <a href="/#about" className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors">About</a>
                <span>•</span>
                <a href="/#features" className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors">Features</a>
                <span>•</span>
                <a href="/#privacy" className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors">Privacy Policy</a>
                <span>•</span>
                <a href="/#terms" className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors">Terms of Service</a>
                <span>•</span>
                <a href="/#support" className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors">Contact Support</a>
                <span>•</span>
                <a href="/login" className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors">Login</a>
                <span>•</span>
                <a href="/register" className="font-semibold text-brand-600 dark:text-brand-400 hover:underline">Sign Up</a>
                <span>•</span>
                <Link
                  href="/admin"
                  className="font-bold text-indigo-600 dark:text-indigo-400 hover:underline inline-flex items-center gap-1 px-2 py-0.5 rounded-md bg-indigo-50 dark:bg-indigo-950/60 border border-indigo-200/60 dark:border-indigo-800/60 transition-colors"
                >
                  <ShieldCheck className="w-3.5 h-3.5" />
                  <span>Admin Dashboard</span>
                </Link>
              </nav>
              <div className="text-[11px] text-slate-400 flex items-center gap-2">
                <span>© 2026 CallMate AI</span>
                <span>•</span>
                <span className="text-emerald-600 dark:text-emerald-400 font-medium">DPDP Aligned</span>
              </div>
            </div>
          </footer>
        </AuthProvider>
      </body>
    </html>
  );
}
