export default function RiskBadge({ level }) {
  const l = (level || "unknown").toLowerCase();
  const label =
    l === "high" ? "HIGH RISK" : l === "mid" ? "MID RISK" : l === "low" ? "LOW RISK" : "RISK UNKNOWN";
  const icon = l === "high" ? "▲" : l === "mid" ? "■" : l === "low" ? "●" : "○";
  return (
    <div className={`risk ${l}`} role="status">
      <span aria-hidden>{icon}</span>
      <span>{label}</span>
    </div>
  );
}
