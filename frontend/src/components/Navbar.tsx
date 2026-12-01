"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { useAuth } from "@/lib/auth-context";
import {
  LayoutDashboard,
  PhoneCall,
  Sparkles,
  Mic,
  Calendar,
  History,
  Users,
  Shield,
  Menu,
  X,
  LogOut,
  User as UserIcon,
  Sun,
  Moon,
  Globe,
  HelpCircle,
  Lock,
  Headphones
} from "lucide-react";

export default function Navbar() {
  const { user, logout, isAdmin } = useAuth();
  const pathname = usePathname();
  const [isMobileOpen, setIsMobileOpen] = useState(false);
  const [isDark, setIsDark] = useState(false);

  useEffect(() => {
    const isDarkMode = document.documentElement.classList.contains("dark");
    setIsDark(isDarkMode);

    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") {
        setIsMobileOpen(false);
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  const toggleDarkMode = () => {
    if (document.documentElement.classList.contains("dark")) {
      document.documentElement.classList.remove("dark");
      localStorage.setItem("theme", "light");
      setIsDark(false);
    } else {
      document.documentElement.classList.add("dark");
      localStorage.setItem("theme", "dark");
      setIsDark(true);
    }
  };

  const navLinks = [
    { href: "/dashboard", label: "Dashboard", icon: LayoutDashboard },
    { href: "/calls", label: "Calls", icon: PhoneCall },
    { href: "/contacts", label: "Contacts", icon: Users },
    { href: "/composer", label: "AI Composer", icon: Sparkles },
    { href: "/voices", label: "Voice Studio", icon: Mic },
    { href: "/schedules", label: "Schedules", icon: Calendar },
    { href: "/history", label: "Call History", icon: History },
  ];

  if (isAdmin) {
    navLinks.push({ href: "/admin", label: "Admin Panel", icon: Shield });
  }

  const publicLinks = [
    { href: "/#top", label: "Home" },
    { href: "/#how-it-works", label: "How It Works" },
    { href: "/#features", label: "Features" },
    { href: "/#privacy", label: "Security" },
    { href: "/admin", label: "Admin" },
  ];

  return (
    <header className="sticky top-0 z-50 transition-colors">
      {/* Top Banner */}
      <div className="bg-gradient-to-r from-slate-900 via-brand-950 to-slate-900 text-white text-[11px] py-1.5 px-4 border-b border-brand-900/40">
        <div className="max-w-7xl mx-auto flex items-center justify-between gap-4 overflow-x-auto no-scrollbar">
          <div className="flex items-center gap-3 sm:gap-4 shrink-0">
            <div className="flex items-center gap-1.5 font-semibold text-brand-300">
              <span className="w-2 h-2 rounded-full bg-emerald-400 animate-pulse" />
              <span>AI Powered Voice & Calls</span>
            </div>
            <span className="text-slate-600 hidden sm:inline">•</span>
            <span className="hidden sm:inline text-slate-300">Smart Scheduling</span>
            <span className="text-slate-600 hidden md:inline">•</span>
            <span className="hidden md:inline text-slate-300">Transcription & Summaries</span>
            <span className="text-slate-600 hidden lg:inline">•</span>
            <span className="hidden lg:inline text-slate-300 font-medium">Multi-Language (Kannada | English | Hindi)</span>
            <span className="text-slate-600 hidden xl:inline">•</span>
            <span className="hidden xl:inline text-emerald-400 font-medium">Secure & Private</span>
          </div>

          <div className="flex items-center gap-3 shrink-0 ml-auto">
            <span className="hidden md:inline italic text-brand-200 font-serif tracking-wide text-xs">
              Call Smarter, Live Better
            </span>
            {/* Light / Dark Mode Toggle */}
            <div className="flex items-center p-0.5 rounded-full bg-slate-800/80 border border-slate-700/60 text-[10px]">
              <button
                onClick={() => {
                  if (isDark) toggleDarkMode();
                }}
                className={`flex items-center gap-1 px-2 py-0.5 rounded-full transition-all ${
                  !isDark ? "bg-white text-slate-900 font-bold shadow-sm" : "text-slate-400 hover:text-white"
                }`}
              >
                <Sun className="w-3 h-3 text-amber-500" />
                <span className="hidden sm:inline">Light</span>
              </button>
              <button
                onClick={() => {
                  if (!isDark) toggleDarkMode();
                }}
                className={`flex items-center gap-1 px-2 py-0.5 rounded-full transition-all ${
                  isDark ? "bg-brand-600 text-white font-bold shadow-sm" : "text-slate-400 hover:text-white"
                }`}
              >
                <Moon className="w-3 h-3 text-brand-200" />
                <span className="hidden sm:inline">Dark</span>
              </button>
            </div>
          </div>
        </div>
      </div>

      {/* Main Navigation Bar */}
      <div className="glass border-b border-slate-200/80 dark:border-slate-800/80">
        <div className="max-w-7xl mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between">
          {/* Brand Logo */}
          <Link href={user ? "/dashboard" : "/"} className="flex items-center gap-2.5 group">
            <div className="w-10 h-10 rounded-xl bg-gradient-to-tr from-brand-600 via-indigo-600 to-blue-500 flex items-center justify-center text-white shadow-glow transition-transform group-hover:scale-105">
              <PhoneCall className="w-5 h-5" />
            </div>
            <div>
              <div className="flex items-center gap-1.5">
                <span className="font-extrabold text-lg tracking-tight text-slate-900 dark:text-white">
                  CallMate<span className="text-brand-600 dark:text-brand-400">.AI</span>
                </span>
                <span className="text-[10px] uppercase font-bold tracking-wider px-1.5 py-0.5 rounded-full bg-brand-100 text-brand-700 dark:bg-brand-950 dark:text-brand-300 border border-brand-200 dark:border-brand-800">
                  India
                </span>
              </div>
              <p className="text-[10px] text-slate-500 dark:text-slate-400 font-medium -mt-0.5">
                Your Personal AI Call Assistant
              </p>
            </div>
          </Link>

          {/* Desktop Navigation */}
          {user ? (
            <nav className="hidden md:flex items-center gap-1">
              {navLinks.map((item) => {
                const Icon = item.icon;
                const isActive = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    className={`flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-sm font-medium transition-colors ${
                      isActive
                        ? "bg-brand-50 text-brand-700 dark:bg-brand-950/60 dark:text-brand-300 font-semibold shadow-sm"
                        : "text-slate-600 hover:text-slate-900 hover:bg-slate-100/70 dark:text-slate-300 dark:hover:text-white dark:hover:bg-slate-800/50"
                    }`}
                  >
                    <Icon className="w-4 h-4 text-brand-500" />
                    {item.label}
                  </Link>
                );
              })}
            </nav>
          ) : (
            <nav className="hidden md:flex items-center gap-6 text-xs font-semibold text-slate-600 dark:text-slate-300">
              {publicLinks.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  className="hover:text-brand-600 dark:hover:text-brand-400 transition-colors"
                >
                  {link.label}
                </Link>
              ))}
            </nav>
          )}

          {/* Actions / Profile */}
          <div className="flex items-center gap-2.5">
            {user ? (
              <div className="flex items-center gap-2">
                <Link
                  href="/profile"
                  className="hidden sm:flex items-center gap-2 px-3 py-1.5 rounded-xl border border-slate-200 dark:border-slate-800 bg-white/70 dark:bg-slate-900/70 hover:border-brand-300 transition-colors"
                >
                  <div className="w-6 h-6 rounded-full bg-brand-100 dark:bg-brand-900 text-brand-600 dark:text-brand-300 flex items-center justify-center text-xs font-bold">
                    {user.full_name?.charAt(0) || "U"}
                  </div>
                  <div className="text-left text-xs">
                    <p className="font-semibold text-slate-900 dark:text-white truncate max-w-[100px]">
                      {user.full_name?.split(" ")[0]}
                    </p>
                    <p className="text-[10px] text-slate-500 uppercase tracking-wider">
                      {user.role}
                    </p>
                  </div>
                </Link>
                <button
                  onClick={logout}
                  className="p-2 rounded-xl text-rose-500 hover:bg-rose-50 dark:hover:bg-rose-950/40 transition-colors"
                  title="Log Out"
                >
                  <LogOut className="w-4 h-4" />
                </button>
              </div>
            ) : (
              <div className="flex items-center gap-2">
                <Link
                  href="/login"
                  className="px-4 py-1.5 rounded-xl text-xs font-semibold text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800 transition-colors"
                >
                  Log In
                </Link>
                <Link
                  href="/register"
                  className="px-4 py-1.5 rounded-xl text-xs font-bold text-white bg-gradient-to-r from-brand-600 to-indigo-600 hover:from-brand-500 hover:to-indigo-500 shadow-glow transition-all"
                >
                  Get Started
                </Link>
              </div>
            )}

            {/* Mobile menu button */}
            <button
              type="button"
              onClick={() => setIsMobileOpen(!isMobileOpen)}
              aria-label="Toggle navigation menu"
              aria-expanded={isMobileOpen}
              aria-controls="mobile-navigation"
              className="md:hidden p-2 rounded-xl text-slate-600 dark:text-slate-300 hover:bg-slate-100 dark:hover:bg-slate-800 focus-visible:ring-2 focus-visible:ring-brand-500 outline-none"
            >
              {isMobileOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
            </button>
          </div>
        </div>
      </div>

      {/* Mobile Drawer */}
      {isMobileOpen && (
        <div
          id="mobile-navigation"
          role="navigation"
          aria-label="Mobile Navigation"
          className="md:hidden glass border-b border-slate-200 dark:border-slate-800 px-4 pt-2 pb-4 space-y-1 animate-in slide-in-from-top-2"
        >
          {user ? (
            <>
              {navLinks.map((item) => {
                const Icon = item.icon;
                const isActive = pathname === item.href;
                return (
                  <Link
                    key={item.href}
                    href={item.href}
                    onClick={() => setIsMobileOpen(false)}
                    className={`flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium ${
                      isActive
                        ? "bg-brand-500 text-white font-semibold"
                        : "text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                    }`}
                  >
                    <Icon className="w-4 h-4" />
                    {item.label}
                  </Link>
                );
              })}
              <Link
                href="/profile"
                onClick={() => setIsMobileOpen(false)}
                className="flex items-center gap-2.5 px-3 py-2 rounded-xl text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
              >
                <UserIcon className="w-4 h-4 text-brand-500" />
                Profile & Settings
              </Link>
            </>
          ) : (
            <>
              {publicLinks.map((link) => (
                <Link
                  key={link.href}
                  href={link.href}
                  onClick={() => setIsMobileOpen(false)}
                  className="block px-3 py-2 rounded-xl text-sm font-medium text-slate-700 dark:text-slate-200 hover:bg-slate-100 dark:hover:bg-slate-800"
                >
                  {link.label}
                </Link>
              ))}
              <div className="pt-2 border-t border-slate-200 dark:border-slate-800 flex gap-2">
                <Link
                  href="/login"
                  onClick={() => setIsMobileOpen(false)}
                  className="flex-1 text-center py-2 rounded-xl text-xs font-semibold glass"
                >
                  Log In
                </Link>
                <Link
                  href="/register"
                  onClick={() => setIsMobileOpen(false)}
                  className="flex-1 text-center py-2 rounded-xl text-xs font-bold text-white bg-brand-600"
                >
                  Get Started
                </Link>
              </div>
            </>
          )}
        </div>
      )}
    </header>
  );
}
