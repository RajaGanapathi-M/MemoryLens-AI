import React, { createContext, useContext, useEffect, useState } from "react";
import { api } from "../api/client";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem("memorylens_access");
    if (!token) {
      setLoading(false);
      return;
    }
    api.get("/api/auth/me").then(({ data }) => setUser(data)).catch(() => {
      localStorage.removeItem("memorylens_access");
      localStorage.removeItem("memorylens_refresh");
    }).finally(() => setLoading(false));
  }, []);

  const login = async (email, password) => {
    const { data } = await api.post("/api/auth/login", { email, password });
    localStorage.setItem("memorylens_access", data.access_token);
    localStorage.setItem("memorylens_refresh", data.refresh_token);
    const me = await api.get("/api/auth/me");
    setUser(me.data);
  };

  const register = async (email, full_name, password) => {
    await api.post("/api/auth/register", { email, full_name, password });
    await login(email, password);
  };

  const logout = () => {
    localStorage.removeItem("memorylens_access");
    localStorage.removeItem("memorylens_refresh");
    setUser(null);
  };

  return <AuthContext.Provider value={{ user, loading, login, register, logout, setUser }}>{children}</AuthContext.Provider>;
}

export const useAuth = () => useContext(AuthContext);
