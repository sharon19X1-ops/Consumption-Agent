import { usd, num } from "../format.js";

export default function SummaryCards({ summary }) {
  const cards = [
    { label: "Total tokens", value: num(summary.usage_tokens) },
    { label: "Usage cost", value: usd(summary.usage_cost_usd), cost: true },
    { label: "Subscriptions /mo", value: usd(summary.subscriptions_monthly_usd), cost: true },
    { label: "Grand total", value: usd(summary.grand_total_usd), cost: true },
    { label: "Untracked tools", value: num(summary.untracked_tools) },
  ];
  return (
    <div className="cards">
      {cards.map((c) => (
        <div className="card" key={c.label}>
          <div className="label">{c.label}</div>
          <div className={`value${c.cost ? " cost" : ""}`}>{c.value}</div>
        </div>
      ))}
    </div>
  );
}
