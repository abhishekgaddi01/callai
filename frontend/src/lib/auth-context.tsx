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
  timezone: string;
}

interface AuthContextType {
  user: User | null;
  token: string | null;
  isLoading: boolean;
  login: (token: string, user: User) => void;
  logout: () => void;
  refreshProfile: () => Promise<void>;
  isAdmin: boolean;
  isSuperAdmin: boolean;
}

const AuthContext = createContext<AuthContextType | undefined>(undefined);

export function AuthProvider({ children }: { children: React.ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [token, setToken] = useState<string | null>(null);
  const [isLoading, setIsLoading] = useState(true);
  const router = useRouter();

  useEffect(() => {
    const savedToken = getStoredToken();
    const savedUser = typeof window !== "undefined" ? localStorage.getItem("callmate_user") : null;

    if (savedToken && savedUser) {
      try {
        setToken(savedToken);
        setUser(JSON.parse(savedUser));
        // Silently re-verify with backend
        api.getProfile().then((userData) => {
          setUser(userData);
          localStorage.setItem("callmate_user", JSON.stringify(userData));
        }).catch(() => {
          // Token expired or invalid
          removeStoredToken();
          setToken(null);
          setUser(null);
        });
      } catch (e) {
        removeStoredToken();
      }
    }
    setIsLoading(false);
  }, []);

  const login = (newToken: string, newUser: User) => {
    setStoredToken(newToken);
    localStorage.setItem("callmate_user", JSON.stringify(newUser));
    setToken(newToken);
    setUser(newUser);
  };

  const logout = () => {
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

  return (
    <AuthContext.Provider
      value={{
        user,
        token,
        isLoading,
        login,
        logout,
        refreshProfile,
        isAdmin,
        isSuperAdmin,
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
