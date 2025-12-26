import { createContext, useContext, useEffect, useState } from "react";
import api from "../api/axios";

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [token, setToken] = useState(sessionStorage.getItem("access_token"));
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(!!token);

  useEffect(() => {
    async function fetchMe() {
      if (!token) return;
      try {
        const { data } = await api.get("/auth/me");
        setUser(data);
        if (import.meta.env && import.meta.env.DEV) {
          try { console.log("/auth/me →", data); } catch {}
        }
        // If user profile contains avatarUrl, cache it and notify preloaded iframe
        try {
          if (data && data.avatarUrl) {
            localStorage.setItem("avatar_url", data.avatarUrl);
            const frame = document.getElementById("avatar-preload-iframe");
            frame?.contentWindow?.postMessage({ type: "avatar_url", url: data.avatarUrl }, "*");
          }
        } catch {}
      } catch {
        // token invalid -> wipe
        try { sessionStorage.removeItem("access_token"); } catch {}
        setToken(null);
        setUser(null);
      } finally {
        setLoading(false);
      }
    }
    fetchMe();
  }, [token]);

  const login = async (email, password) => {
    // backend expects x-www-form-urlencoded 'username'+'password'
    const params = new URLSearchParams();
    params.append("username", email);
    params.append("password", password);
    const { data } = await api.post("/auth/login", params, {
      headers: { "Content-Type": "application/x-www-form-urlencoded" },
    });
    sessionStorage.setItem("access_token", data.access_token);
    setToken(data.access_token);
    const me = await api.get("/auth/me");
    setUser(me.data);
    if (import.meta.env && import.meta.env.DEV) {
      try { console.log("/auth/me (after login) →", me.data); } catch {}
    }
    try {
      if (me.data && me.data.avatarUrl) {
        localStorage.setItem("avatar_url", me.data.avatarUrl);
        const frame = document.getElementById("avatar-preload-iframe");
        frame?.contentWindow?.postMessage({ type: "avatar_url", url: me.data.avatarUrl }, "*");
      }
    } catch {}
  };

  const signup = async (payload) => {
    const { data } = await api.post("/auth/signup", payload);
    return data;
  };

  const logout = () => {
    try { sessionStorage.removeItem("access_token"); } catch {}
    setToken(null);
    setUser(null);
  };

  const updateClass = async (clazz) => {
    const { data } = await api.patch("/auth/me/class", { clazz });
    setUser(data);
  };

  return (
    <AuthContext.Provider value={{ token, user, loading, login, signup, logout, updateClass }}>
      {children}
    </AuthContext.Provider>
  );
}

export function useAuth() {
  return useContext(AuthContext);
}
