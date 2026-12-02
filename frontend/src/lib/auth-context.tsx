"use client";

import React, { createContext, useContext, useState, useEffect } from "react";
import { useRouter } from "next/navigation";
import { api, getStoredToken, setStoredToken, removeStoredToken } from "./api";

export interface User {
  id: number;
  email: string;
  full_name: string;
  phone?: string;
  role: "USER" | "ADMIN" | "SUPERADMIN";
  status: "ACTIVE" | "SUSPENDED" | "PENDING_VERIFICATION";
  preferred_language: string;
  preferred_voice?: string;
  email_verified?: boolean;
  phone_verified?: boolean;
  onboarding_completed?: boolean;
  timezone: string;
  notification_preferences?: string;
  allow_profile_sharing?: boolean;
  created_at?: string;
  last_login_at?: string;
  custom_role?: string;
  allowed_modules?: string;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (token: string, user: User) => void;
  updateUser: (updatedUser: Partial<User>) => void;
  logout: () => void;
  refreshProfile: () => Promise<void>;
  isAdmin: boolean;
  isSuperAdmin: boolean;
  hasModuleAccess: (moduleName: string) => boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    let active = true;

    const handleUnauthorized = () => {
      if (!active) return;
      setToken(null);
      setUser(null);
      setIsLoading(false);
    };

    window.addEventListener("callmate:unauthorized", handleUnauthorized);

    const initAuth = async () => {
      const savedToken = getStoredToken();
      const savedUser = typeof window !== "undefined" ? localStorage.getItem("callmate_user") : null;

      if (savedToken && savedUser) {
        try {
          setToken(savedToken);
          setUser(JSON.parse(savedUser));
          // Verify token with backend before releasing protected pages
          const userData = await api.getProfile();
          if (active) {
            setUser(userData);
            localStorage.setItem("callmate_user", JSON.stringify(userData));
          }
        } catch (err: any) {
          if (active && (err?.status === 401 || err?.status === 403 || err instanceof SyntaxError)) {
            removeStoredToken();
            setToken(null);
            setUser(null);
          }
        }
      } else if (savedToken && !savedUser) {
        try {
          setToken(savedToken);
          const userData = await api.getProfile();
          if (active) {
            setUser(userData);
            localStorage.setItem("callmate_user", JSON.stringify(userData));
          }
        } catch (err: any) {
          if (active && (err?.status === 401 || err?.status === 403)) {
            removeStoredToken();
            setToken(null);
            setUser(null);
          }
        }
      }

      if (active) {
        setIsLoading(false);
      }
    };

    initAuth();

    return () => {
      active = false;
      window.removeEventListener("callmate:unauthorized", handleUnauthorized);
    };
  }, []);

  const login = (newToken: string, newUser: User) => {
    setStoredToken(newToken);
    localStorage.setItem("callmate_user", JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  };

  const updateUser = (updatedFields: Partial<User>) => {
    setUser((prev) => {
      if (!prev) return null;
      const merged = { ...prev, ...updatedFields };
      localStorage.setItem("callmate_user", JSON.stringify(merged));
      return merged;
    });
  };

  const logout = () => {
    api.logout().catch(() => {});
    removeStoredToken();
    setToken(null);
    setUser(null);
    router.push("/login");
  };

  const refreshProfile = async () => {
    try {
      const updated = await api.getProfile();
      setUser(updated);
      localStorage.setItem("callmate_user", JSON.stringify(updated));
    } catch (e) {
      console.error("Failed to refresh profile", e);
    }
  };

  const isAdmin = user?.role === "ADMIN" || user?.role === "SUPERADMIN";
  const isSuperAdmin = user?.role === "SUPERADMIN";

  const hasModuleAccess = (moduleName: string): boolean => {
    if (!user) return false;
    if (user.role === "SUPERADMIN") return true;
    if (!isAdmin) return false;
    if (!user.allowed_modules) return ["Dashboard", "Calls", "Users"].includes(moduleName);
    try {
      const allowed = JSON.parse(user.allowed_modules);
      if (Array.isArray(allowed)) {
        return allowed.map((m: string) => m.toLowerCase()).includes(moduleName.toLowerCase()) || allowed.includes("*");
      }
    } catch {
      return true;
    }
    return true;
  };

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        login,
        updateUser,
        logout,
        refreshProfile,
        isAdmin,
        isSuperAdmin,
        hasModuleAccess,
      }}
    >
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) {
    throw new Error("useAuth must be used within an AuthProvider");
  }
  return context;
}
