import { useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { api } from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import StatusBar from "../components/StatusBar.jsx";
import RiskBadge from "../components/RiskBadge.jsx";
import Freshness from "../components/Freshness.jsx";
import Timeline from "../components/Timeline.jsx";

export default function CaseDetail() {
  const { id } = useParams();
  const { user } = useAuth();
  const [pack, setPack] = useState(null);
  const [state, setState] = useState(null);
  const [err, setErr] = useState("");

  async function load() {
    try {
      const [ev, st] = await Promise.all([
        api(`/api/encounters/${id}/events`, { token: user.token }),
        api(`/api/encounters/${id}/state`, { token: user.token }),
      ]);
      setPack(ev);
      setState(st);
      setErr("");
    } catch (e) {
      setErr(e.message);
    }
  }
  useEffect(() => {
    load();
    const t = setInterval(load, 8000);
    return () => clearInterval(t);
  }, [id]);

  return (
    <div className="app-shell">
      <StatusBar />
      {err && <p className="err">{err}</p>}
      <h2>{pack?.mother_label || "Encounter"}</h2>
      <p className="muted"><span className="kbd">{pack?.mother_token}</span></p>
      {pack?.demo_profile && <span className="chip demo">Simulated demo profile {pack.demo_profile}</span>}
      <RiskBadge level={state?.risk_level} />
      <Freshness state={state} />
      <button className="btn secondary" onClick={load}>Refresh state</button>
      <div className="card">
        <h2>Complete event timeline</h2>
        <Timeline events={state?.events || []} />
      </div>
    </div>
  );
}
