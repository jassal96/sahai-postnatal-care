import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import StatusBar from "../components/StatusBar.jsx";

const ROLES = ["ASHA", "ANM", "SUPERVISOR", "ADMIN"];

export default function Login() {
  const [role, setRole] = useState("ASHA");
  const [userId, setUserId] = useState("");
  const [pin, setPin] = useState("");
  const [err, setErr] = useState("");
  const [busy, setBusy] = useState(false);
  const { login, notice } = useAuth();
  const nav = useNavigate();

  async function submit(e) {
    e.preventDefault();
    setErr("");
    setBusy(true);
    try {
      const session = await api("/api/auth/login", {
        method: "POST",
        body: { user_id: userId, pin, role },
      });
      login(session);
      nav("/home");
    } catch (ex) {
      setPin("");
      setErr(ex.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="app-shell">
      <StatusBar />
      <h1>Worker sign-in</h1>
      <p className="lead">Access your postnatal care dashboard.</p>
      <form className="card" onSubmit={submit}>
        <strong>Account role</strong>
        <p className="muted">Choose your assigned role. Reloading this page ends the local session.</p>
        {notice && <p role="status">{notice}</p>}
        <div className="role-grid" role="group" aria-label="Account role">
          {ROLES.map((r) => (
            <button aria-pressed={role === r} key={r} type="button" className={`role ${role === r ? "on" : ""}`} onClick={() => {
              setRole(r);
              setPin("");
            }}>
              {r === "ASHA" ? "ASHA Worker" : r === "ANM" ? "ANM" : r === "ADMIN" ? "Admin" : "Supervisor"}
            </button>
          ))}
        </div>
        <label htmlFor="worker-id" className="field">Worker ID</label>
        <input id="worker-id" type="text" required value={userId} onChange={(e) => setUserId(e.target.value)} autoComplete="username" />
        <label htmlFor="worker-pin" className="field">PIN</label>
        <input id="worker-pin" required inputMode="numeric" type="password" value={pin} onChange={(e) => setPin(e.target.value)} autoComplete="current-password" />
        {err && <p className="err" role="alert">{err}</p>}
        <div style={{ height: 12 }} />
        <button className="btn primary" disabled={busy}>{busy ? "Signing in…" : "Enter SahAI"}</button>
      </form>
      <p className="disclaimer">
        Research demo. Risk scoring needs a separately installed model.
        It does not diagnose, prescribe, or declare anyone medically safe.
      </p>
    </div>
  );
}
