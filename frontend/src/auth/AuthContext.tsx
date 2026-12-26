import React, { createContext, useContext, useEffect, useState } from "react";
import { apiRequest, TOKEN_STORAGE_KEY } from "../api/client";
import type { TokenResponse, User } from "../types/api";

interface AuthContextValue {
  user: User | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  logout: () => void;
}

const AuthContext = createContext<AuthContextValue | undefined>(undefined);

export const AuthProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem(TOKEN_STORAGE_KEY);
    if (!token) {
      setLoading(false);
      return;
    }
    apiRequest<User>("/auth/me")
      .then((me) => setUser(me))
      .catch(() => {
        localStorage.removeItem(TOKEN_STORAGE_KEY);
        setUser(null);
      })
      .finally(() => setLoading(false));
  }, []);

  const login = async (email: string, password: string) => {
    // OAuth2 password flow expects form-encoded username + password
    const form = new URLSearchParams();
    form.set("username", email.trim());
    form.set("password", password);
    const tokenResp = await apiRequest<TokenResponse>("/auth/login", {
      method: "POST",
      body: form,
    });
    localStorage.setItem(TOKEN_STORAGE_KEY, tokenResp.access_token);
    const me = await apiRequest<User>("/auth/me");
    setUser(me);
  };

  const logout = () => {
    localStorage.removeItem(TOKEN_STORAGE_KEY);
    setUser(null);
  };

  return (
    <AuthContext.Provider value={{ user, loading, login, logout }}>
      {children}
    </AuthContext.Provider>
  );
};

export function useAuth(): AuthContextValue {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error("useAuth must be used inside AuthProvider");
  return ctx;
}
