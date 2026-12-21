import { createContext, useContext, useEffect, useMemo, useState } from "react";
import { api, onUnauthorized } from "../services/api.js";

const AuthContext = createContext(null);

function clearCase() {
  try {
    sessionStorage.removeItem("sahai.lastScore");
    sessionStorage.removeItem("sahai.demoProfile");
  } catch { /* storage disabled */ }
}

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [notice, setNotice] = useState("");
  useEffect(() => {
    clearCase();
    // Older versions persisted the entire login response indefinitely.
    try { localStorage.removeItem("sahai.session"); } catch { /* storage disabled */ }
  }, []);

  useEffect(() => {
    if (!user) return;
    const expire = () => {
      clearCase();
      setUser(null);
      setNotice("Session expired. Sign in again.");
    };
    const stop = onUnauthorized(user.token, expire);
    const timer = setTimeout(expire, Math.max(0, Date.parse(user.expires_at) - Date.now()));
    return () => { stop(); clearTimeout(timer); };
  }, [user]);

  const value = useMemo(() => ({
    user,
    notice,
    login(session) {
      setNotice("");
      setUser(session);
    },
    async logout() {
      clearCase();
      setUser(null);
      try {
        await api("/api/auth/logout", { method: "POST", token: user.token });
      } catch {
        setNotice("Signed out on this device. Server sign-out could not be confirmed.");
      }
    },
  }), [user, notice]);
  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  return useContext(AuthContext);
}
