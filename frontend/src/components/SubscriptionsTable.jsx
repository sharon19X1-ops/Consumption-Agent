import { usd } from "../format.js";

export default function SubscriptionsTable({ subscriptions }) {
  if (!subscriptions || subscriptions.length === 0) return null;
  return (
    <>
      <h2>
        🧾 Subscriptions <span className="sub">(incl. cancelled)</span>
      </h2>
      <table>
        <thead>
          <tr>
            <th>Tool</th>
            <th>Status</th>
            <th>Plan</th>
            <th className="num">Monthly</th>
            <th>Started</th>
            <th>Cancelled</th>
            <th>Notes</th>
          </tr>
        </thead>
        <tbody>
          {subscriptions.map((s, i) => (
            <tr key={i} className={s.is_active ? "" : "cancelled-row"}>
              <td>
                <b>{s.name}</b>
              </td>
              <td>
                <span className={`chip ${s.status.toLowerCase()}`}>{s.status}</span>
              </td>
              <td>{s.plan || "—"}</td>
              <td className="num">{usd(s.monthly_usd)}</td>
              <td>{s.started || "—"}</td>
              <td>{s.cancelled_on || "—"}</td>
              <td className="sub">{s.notes || ""}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </>
  );
}
