import { useMemo, useState } from "react";
import { usd, num } from "../format.js";

const COLUMNS = [
  { key: "provider", label: "Provider", numeric: false },
  { key: "tool", label: "Tool", numeric: false },
  { key: "description", label: "Description", numeric: false },
  { key: "input_tokens", label: "Input", numeric: true },
  { key: "output_tokens", label: "Output", numeric: true },
  { key: "cost_usd", label: "Cost", numeric: true },
];

export default function DetailTable({ tools }) {
  const [sort, setSort] = useState({ key: "cost_usd", dir: "desc" });
  const [filter, setFilter] = useState("");

  const rows = useMemo(() => {
    const q = filter.trim().toLowerCase();
    const filtered = (tools || []).filter(
      (t) =>
        !q ||
        t.tool.toLowerCase().includes(q) ||
        t.provider.toLowerCase().includes(q)
    );
    const { key, dir } = sort;
    const sign = dir === "asc" ? 1 : -1;
    return [...filtered].sort((a, b) => {
      const av = a[key];
      const bv = b[key];
      if (typeof av === "number" && typeof bv === "number") return (av - bv) * sign;
      return String(av).localeCompare(String(bv)) * sign;
    });
  }, [tools, sort, filter]);

  const onSort = (key) =>
    setSort((s) =>
      s.key === key ? { key, dir: s.dir === "asc" ? "desc" : "asc" } : { key, dir: "desc" }
    );

  return (
    <>
      <div className="table-toolbar">
        <input
          className="search"
          placeholder="Filter by tool or provider…"
          value={filter}
          onChange={(e) => setFilter(e.target.value)}
        />
      </div>
      <table>
        <thead>
          <tr>
            {COLUMNS.map((c) => (
              <th
                key={c.key}
                className={`sortable${c.numeric ? " num" : ""}`}
                onClick={() => onSort(c.key)}
              >
                {c.label}
                {sort.key === c.key ? (sort.dir === "asc" ? " ▲" : " ▼") : ""}
              </th>
            ))}
            <th>Billing</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((t, i) => (
            <tr key={i}>
              <td>{t.provider}</td>
              <td>
                <b>{t.tool}</b>
              </td>
              <td>{t.description}</td>
              <td className="num">{num(t.input_tokens)}</td>
              <td className="num">{num(t.output_tokens)}</td>
              <td className="num">{usd(t.cost_usd)}</td>
              <td>
                <code>{t.billing}</code>
              </td>
            </tr>
          ))}
          {rows.length === 0 && (
            <tr>
              <td colSpan={7} className="sub">
                No usage data for this period.
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </>
  );
}
