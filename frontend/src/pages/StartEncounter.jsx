import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api } from "../services/api.js";
import { scanTag, nfcHint } from "../services/nfc.js";
import { useAuth } from "../context/AuthContext.jsx";
import StatusBar from "../components/StatusBar.jsx";

const DEMOS = [
  { token: "SAHAI-M-DEMOA", label: "Demo Mother A", hint: "Expected low-range vitals" },
  { token: "SAHAI-M-DEMOB", label: "Demo Mother B", hint: "Expected mid-range vitals" },
  { token: "SAHAI-M-DEMOC", label: "Demo Mother C", hint: "Expected high-range vitals" },
];

export default function StartEncounter() {
  const { user } = useAuth();
  const nav = useNavigate();
  const [token, setToken] = useState("");
  const [resolvedSource, setResolvedSource] = useState("manual");
  const [resolved, setResolved] = useState(null);
  const [err, setErr] = useState("");
  const [nfcMsg, setNfcMsg] = useState("");

  async function resolve(tok, source) {
    setErr("");
    setResolved(null);
    const r = await api("/api/nfc/resolve", { method: "POST", token: user.token, body: { token: tok, source } });
    setResolvedSource(source);
    setResolved(r);
    setToken(r.mother_token);
  }

  async function onNfc() {
    setNfcMsg("Hold the phone near the mother's tag…");
    try {
      const raw = await scanTag();
      setNfcMsg("Tag read. Resolving token on device/backend — no clinical data was on the tag.");
      await resolve(raw, "nfc");
    } catch (e) {
      if (String(e.message).includes("WEB_NFC_UNAVAILABLE")) {
        setNfcMsg("Web NFC is not available on this device. Enter the mother token below.");
      } else {
        setErr(e.message);
      }
    }
  }

  async function begin(source) {
    try {
      const enc = await api("/api/encounters", {
        method: "POST",
        token: user.token,
        body: { mother_token: resolved.mother_token, source, remote_mode: true },
      });
      sessionStorage.setItem("sahai.demoProfile", resolved.demo_profile || "");
      nav(`/encounter/${enc.encounter_id}/vitals`);
    } catch (e) {
      setErr(e.message);
    }
  }

  return (
    <div className="app-shell">
      <StatusBar />
      <h2>Identify mother</h2>
      <p className="lead">NFC identifies the encounter. The tag holds only a pseudonymous token.</p>
      <button className="btn primary" onClick={onNfc}>Tap mother's NFC</button>
      {nfcMsg && <p className="muted">{nfcMsg}</p>}
      <p className="disclaimer">{nfcHint()}</p>
      <div className="card">
        <strong>Enter / scan mother ID</strong>
        <p className="muted">Development fallback when NFC hardware is absent.</p>
        <label className="field">Mother token</label>
        <input value={token} onChange={(e) => { setResolved(null); setToken(e.target.value); }} />
        <div style={{ height: 10 }} />
        <button className="btn secondary" type="button" onClick={() => resolve(token, "manual").catch((e) => setErr(e.message))}>
          Resolve token
        </button>
      </div>
      <div className="card">
        <span className="chip demo">DEMO MODE — simulated identities</span>
        {DEMOS.map((d) => (
          <button key={d.token} className="btn secondary" style={{ marginTop: 8 }} onClick={() => resolve(d.token, "manual").catch((e) => setErr(e.message))}>
            {d.label} · {d.hint}
          </button>
        ))}
      </div>
      {err && <p className="err">{err}</p>}
      {resolved && (
        <div className="card">
          <div className="muted">Resolved · {resolved.verification_status}</div>
          <h2>{resolved.display_label}</h2>
          <p><span className="kbd">{resolved.mother_token}</span></p>
          {resolved.demo_profile && <p className="chip demo">Simulated demo profile {resolved.demo_profile}</p>}
          <button className="btn primary" onClick={() => begin(resolvedSource)}>Begin assessment</button>
        </div>
      )}
    </div>
  );
}
