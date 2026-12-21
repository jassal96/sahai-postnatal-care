import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "../services/api.js";
import { useAuth } from "../context/AuthContext.jsx";
import StatusBar from "./StatusBar.jsx";
import "./dashboard.css";

const labels = { high: "High", mid: "Moderate", low: "Low", unknown: "Unscored" };
const statuses = { none: "None", simulated: "Simulated", needed: "Needed", queued: "Queued", sent: "Sent", failed: "Failed" };

function updated(timestamp) {
  return timestamp ? new Date(timestamp).toLocaleString(undefined, {
    month: "short", day: "numeric", hour: "numeric", minute: "2-digit"
  }) : "No update";
}

export default function CaseDashboard({ supervisory = false }) {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");
  const [level, setLevel] = useState("all");
  const [search, setSearch] = useState("");

  useEffect(() => {
    let timer;
    const controller = new AbortController();
    async function load() {
      try {
        const next = await api("/api/dashboard", {token: user.token, signal: controller.signal});
        if (controller.signal.aborted) return;
        setData(next);
        setError("");
      } catch (err) {
        if (controller.signal.aborted) return;
        setError(err.message);
        setData(null);
      }
      timer = setTimeout(load, supervisory ? 10000 : 20000);
    }
    load();
    return () => { controller.abort(); clearTimeout(timer); };
  }, [user.token, supervisory]);

  const summary = data?.summary;
  const budget = summary?.api_budget;
  const cases = (data?.cases || []).filter(row => {
    const terms = [row.mother_label, row.mother_token, row.worker_id].join(" ").toLowerCase();
    return (level === "all" || level === (row.risk_level ?? "unknown")) &&
      terms.includes(search.trim().toLowerCase());
  });
  const stats = [
    ["Open cases", summary?.total_active_encounters],
    ["High risk", summary?.high_risk],
    ["Awaiting follow-up", summary?.pending_escalations],
    ["Unscored", summary?.unknown_risk]
  ];

  return <div className="app-shell board">
    <StatusBar />
    <main>
      <div className="board-title">
        <div>
          <div className="eyebrow">Postnatal care &nbsp; / &nbsp; Research demo</div>
          <h1>{supervisory ? "Team overview" : "My caseload"}</h1>
          <p>{supervisory ? "Open encounters across the team" : "Open encounters you created"} · {data?.today_encounters ?? "—"} started today (UTC)</p>
        </div>
        {user.role !== "SUPERVISOR" && <Link to="/encounter/new" className="btn primary"><span aria-hidden="true">＋</span> Start encounter</Link>}
      </div>
      {error && <p className="err" role="alert">{error} · Retrying automatically</p>}
      <dl className="metrics">{stats.map(([name, count]) =>
        <div key={name}><dt>{name}</dt><dd>{count ?? "—"}</dd></div>)}</dl>
      <section className="records" aria-label="Open encounters">
        <div className="tools">
          <h2>Encounters <small>{data ? cases.length : "—"}</small></h2>
          <input type="search" aria-label="Search encounters" placeholder="Search records" value={search} onChange={e => setSearch(e.target.value)}/>
          <select aria-label="Risk level" value={level} onChange={e => setLevel(e.target.value)}>
            <option value="all">All risk levels</option>
            {Object.entries(labels).map(([key, value]) => <option key={key} value={key}>{value}</option>)}
          </select>
        </div>
        <div className="case-line headings" aria-hidden="true">
          <span>Record</span><span>Risk level</span><span>Escalation</span><span>Latest event</span><span/>
        </div>
        {cases.map(row => {
          const risk = row.risk_level || "unknown";
          return <Link className="case-line record" key={row.encounter_id} to={`/cases/${row.encounter_id}`}>
            <div><strong>{row.mother_label}</strong><small>{row.mother_token}{supervisory ? " · " + row.worker_id : ""}</small></div>
            <div><span className={"severity " + risk}>{labels[risk]}</span></div>
            <div className="escalation">{statuses[row.escalation_status] || row.escalation_status}</div>
            <div>{updated(row.last_update)}<small>{row.freshness} · {row.verification_status}</small></div>
            <span aria-hidden="true" className="next">›</span>
          </Link>;
        })}
        {!cases.length && <p className="empty" role="status">{error ? "Records unavailable" : !data ? "Loading encounters…" : data.cases.length ? "No records match your filters." : "No open encounters yet."}</p>}
      </section>
      <p className="muted">Event freshness indicates how recently a record changed. It does not establish clinical safety.</p>
      {budget && <details><summary>API usage · ₹{budget.estimated_spend_inr.toFixed(2)} this month</summary>
        <p>{budget.requests_today} requests today · ₹{budget.remaining_inr.toFixed(2)} of ₹{budget.monthly_budget_inr} remaining (estimated) · {budget.status}</p>
      </details>}
    </main>
  </div>;
}
