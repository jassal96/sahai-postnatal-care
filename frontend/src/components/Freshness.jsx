export default function Freshness({ state }) {
  if (!state) return null;
  const live = state.freshness === "live";
  return (
    <div className="card" style={{ background: live ? "#e4f3ea" : "#e8e6e1" }}>
      <strong>{live ? "LIVE" : "STALE"}</strong>
      <p className="muted" style={{ margin: "6px 0 0" }}>
        {live
          ? `Updated ${state.freshness_seconds ?? 0} seconds ago`
          : `Last verified update: ${state.freshness_seconds ? Math.round(state.freshness_seconds / 60) : "?"} minutes ago`}
        <br />
        Source: {state.source || "—"} · {state.verification_status}
      </p>
      <p className="disclaimer" style={{ marginTop: 10 }}>
        {state.medical_safety_note}
      </p>
    </div>
  );
}
