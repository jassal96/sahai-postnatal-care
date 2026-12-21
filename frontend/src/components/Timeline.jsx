export default function Timeline({ events = [] }) {
  return (
    <ol className="timeline">
      {events.map((e) => {
        const t = new Date(e.timestamp);
        const hh = t.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
        const label = e.event_type.replaceAll("_", " ");
        const extra =
          e.event_type === "RISK_SCORED" && e.payload?.risk_level
            ? `: ${String(e.payload.risk_level).toUpperCase()}`
            : "";
        return (
          <li key={e.event_id}>
            <time>{hh}</time>
            <div>
              <strong>{label}</strong>
              {extra}
              <div className="muted">{e.source} · {e.verification_status}</div>
            </div>
          </li>
        );
      })}
    </ol>
  );
}
