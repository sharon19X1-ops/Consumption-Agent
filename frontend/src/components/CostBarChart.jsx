import { usd } from "../format.js";

export default function CostBarChart({ items }) {
  const top = (items || []).slice(0, 8);
  if (top.length === 0) {
    return <p className="sub">No usage cost recorded for this period.</p>;
  }
  const max = Math.max(...top.map((t) => t.cost_usd), 1) || 1;
  return (
    <div className="chart">
      {top.map((t, i) => {
        const pct = Math.max(2, Math.round((t.cost_usd / max) * 100));
        return (
          <div className="bar-row" key={i}>
            <div className="name">
              {t.provider} · {t.tool}
            </div>
            <div className="bar-track">
              <div className="bar" style={{ width: `${pct}%` }} />
            </div>
            <div className="amt">{usd(t.cost_usd)}</div>
          </div>
        );
      })}
    </div>
  );
}
