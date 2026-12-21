import { useEffect, useState } from "react";
import { useNavigate, useParams } from "react-router-dom";
import { api } from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import StatusBar from "../components/StatusBar.jsx";
import RiskBadge from "../components/RiskBadge.jsx";
import Freshness from "../components/Freshness.jsx";
import Timeline from "../components/Timeline.jsx";

export default function Result() {
  const { id } = useParams();
  const { user } = useAuth();
  const nav = useNavigate();
  const [score, setScore] = useState(() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem("sahai.lastScore") || "null");
      return saved?.encounter_id === id ? saved : null;
    } catch {
      return null;
    }
  });
  const [state, setState] = useState(null);
  const [tech, setTech] = useState(false);
  const [q, setQ] = useState("What danger signs should I watch, and should I escalate?");
  const [chat, setChat] = useState(null);
  const [err, setErr] = useState("");

  async function refresh() {
    const s = await api(`/api/encounters/${id}/state`, { token: user.token });
    setState(s);
  }
  useEffect(() => {
    refresh().catch((e) => setErr(e.message));
    const t = setInterval(() => refresh().catch(() => {}), 8000);
    return () => clearInterval(t);
  }, [id]);

  async function ask() {
    setErr("");
    try {
      const r = await api("/api/chat", { method: "POST", token: user.token, body: { encounter_id: id, message: q } });
      setChat(r);
      refresh();
    } catch (e) {
      setErr(e.message);
    }
  }

  if (!score) {
    return (
      <div className="app-shell">
        <StatusBar />
        <p>No local score in this session. Open the case timeline.</p>
        <button className="btn primary" onClick={() => nav(`/cases/${id}`)}>Open live state</button>
      </div>
    );
  }

  return (
    <div className="app-shell">
      <StatusBar extra={score.simulated_demo ? <span className="chip demo">Simulated demo encounter</span> : null} />
      <h2>Assessment</h2>
      <RiskBadge level={score.risk_level} />
      <p className="muted">Confidence {Math.round(score.confidence * 100)}% · {score.model_version} · local classifier (not Gemini)</p>
      <div className="card">
        <h2>Why?</h2>
        {!score.top_factors?.length && <p>Model explanation unavailable.</p>}
        {score.top_factors?.map((f) => (
          <div className="factor" key={f.feature}>
            <strong>{f.plain_language}</strong>
            <div className="muted">{f.feature.replaceAll("_", " ")}</div>
          </div>
        ))}
        <button className="btn ghost small" type="button" onClick={() => setTech((v) => !v)}>
          {tech ? "Hide" : "View"} technical explanation
        </button>
        {tech && (
          <pre className="muted" style={{ whiteSpace: "pre-wrap" }}>{JSON.stringify({ probabilities: score.probabilities, top_factors: score.top_factors }, null, 2)}</pre>
        )}
      </div>
      {score.escalation_triggered && (
        <div className="card" style={{ borderColor: "#a33b32" }}>
          <strong>Automatic escalation</strong>
          <p>High risk triggered the supervisor pathway. {score.disclaimer && ""}</p>
          <span className="chip warn">SIMULATED NOTIFICATION — not a real SMS</span>
        </div>
      )}
      <p className="disclaimer">{score.disclaimer}</p>
      <Freshness state={state} />
      <button className="btn secondary" onClick={() => refresh()}>Refresh state</button>
      <div className="card">
        <h2>WHO-grounded follow-up</h2>
        <p className="muted">Gemini Flash is used only for conversation, and only if budget remains. Otherwise a local evidence template is shown.</p>
        <textarea rows={3} value={q} onChange={(e) => setQ(e.target.value)} />
        <div style={{ height: 8 }} />
        <button className="btn primary" type="button" onClick={ask}>Ask with retrieved guidelines</button>
        {chat && (
          <div style={{ marginTop: 12 }}>
            <p>{chat.reply}</p>
            {!chat.used_gemini && <span className="chip">Local fallback · {chat.fallback_reason}</span>}
            {chat.used_gemini && <span className="chip remote">Gemini Flash (metered)</span>}
            <h2 style={{ marginTop: 12 }}>Evidence</h2>
            {chat.evidence?.map((e) => (
              <p key={e.chunk_id} className="muted"><strong>{e.section}</strong> — {e.snippet}</p>
            ))}
          </div>
        )}
      </div>
      {state?.events && (
        <div className="card">
          <h2>Event timeline</h2>
          <Timeline events={state.events} />
        </div>
      )}
      {err && <p className="err">{err}</p>}
      <button className="btn secondary" onClick={() => nav("/home")}>Back to dashboard</button>
    </div>
  );
}
