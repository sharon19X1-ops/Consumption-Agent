"""Aggregate provider results + discovery + subscriptions into reports.

Produces two artifacts:
  * Markdown  — plain text, used for SMS/WhatsApp summaries and git history.
  * HTML      — a self-contained styled dashboard (no external assets/JS).
"""
from __future__ import annotations

import csv
import html
import io
from collections import defaultdict
from datetime import date

from consumption_agent.models import DiscoveredTool, ProviderResult, Subscription


def _fmt_usd(v: float | None) -> str:
    return f"${v:,.2f}" if v is not None else "—"


def _tool_rollup(results: list[ProviderResult]):
    """Yield (provider, tool, desc, in, out, cost, billing) aggregated by tool."""
    rows = []
    for r in results:
        if not r.ok:
            continue
        by_tool: dict[str, list] = defaultdict(list)
        for rec in r.records:
            by_tool[rec.tool].append(rec)
        for tool, recs in sorted(by_tool.items()):
            rows.append((
                r.provider,
                tool,
                recs[0].description,
                sum(x.input_tokens for x in recs),
                sum(x.output_tokens for x in recs),
                sum(x.cost_usd or 0.0 for x in recs),
                recs[0].billing.get("source", "—"),
            ))
    return rows


# --------------------------------------------------------------------------- #
# JSON (structured) — consumed by the web API / React dashboard
# --------------------------------------------------------------------------- #
def build_data(
    start: date,
    end: date,
    results: list[ProviderResult],
    discovered: list[DiscoveredTool],
    subscriptions: list[Subscription] | None = None,
) -> dict:
    """Build a JSON-serializable snapshot shared by the API and the frontend.

    This is the single source of truth for the numbers; build_html and
    build_markdown render the same rollup for static/email output.
    """
    subscriptions = subscriptions or []
    rows = _tool_rollup(results)

    usage_tokens = sum(r.total_tokens for r in results if r.ok)
    usage_cost = sum(r.total_cost_usd for r in results if r.ok)
    sub_cost = sum(s.monthly_usd or 0.0 for s in subscriptions if s.is_active)

    by_tool = [
        {
            "provider": prov,
            "tool": tool,
            "description": desc,
            "input_tokens": din,
            "output_tokens": dout,
            "total_tokens": din + dout,
            "cost_usd": round(cost, 4),
            "billing": billing,
        }
        for prov, tool, desc, din, dout, cost, billing in rows
    ]

    return {
        "window": {"start": start.isoformat(), "end": end.isoformat()},
        "summary": {
            "providers": [
                {
                    "provider": r.provider,
                    "ok": r.ok,
                    "total_tokens": r.total_tokens,
                    "total_cost_usd": round(r.total_cost_usd, 4),
                }
                for r in results
            ],
            "usage_tokens": usage_tokens,
            "usage_cost_usd": round(usage_cost, 2),
            "subscriptions_monthly_usd": round(sub_cost, 2),
            "grand_total_usd": round(usage_cost + sub_cost, 2),
            "untracked_tools": sum(1 for t in discovered if not t.configured),
        },
        "alerts": [
            {"provider": r.provider, "error": r.error} for r in results if not r.ok
        ],
        "cost_by_tool": sorted(
            (
                {"provider": t["provider"], "tool": t["tool"], "cost_usd": t["cost_usd"]}
                for t in by_tool
            ),
            key=lambda x: x["cost_usd"],
            reverse=True,
        ),
        "tools": by_tool,
        "subscriptions": [
            {
                "name": s.name,
                "status": s.status,
                "plan": s.plan,
                "monthly_usd": s.monthly_usd,
                "started": s.started,
                "cancelled_on": s.cancelled_on,
                "notes": s.notes,
                "is_active": s.is_active,
            }
            for s in subscriptions
        ],
        "discovered": [
            {"name": t.name, "evidence": t.evidence, "configured": t.configured}
            for t in discovered
        ],
    }


# --------------------------------------------------------------------------- #
# CSV (spreadsheet export) — same per-tool rollup as build_data
# --------------------------------------------------------------------------- #
_CSV_COLUMNS = [
    "provider",
    "tool",
    "description",
    "input_tokens",
    "output_tokens",
    "total_tokens",
    "cost_usd",
    "billing",
]


def build_csv(data: dict) -> str:
    """Render the per-tool detail from ``build_data`` as CSV text.

    Consumes the same JSON snapshot the API and HTML use, so the numbers match
    every other artifact. A trailing TOTAL row reconciles with the summary.
    """
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=_CSV_COLUMNS, extrasaction="ignore")
    writer.writeheader()
    for tool in data.get("tools", []):
        writer.writerow({col: tool.get(col, "") for col in _CSV_COLUMNS})

    summary = data.get("summary", {})
    writer.writerow({
        "provider": "TOTAL",
        "tool": "",
        "description": "",
        "input_tokens": "",
        "output_tokens": "",
        "total_tokens": summary.get("usage_tokens", 0),
        "cost_usd": summary.get("usage_cost_usd", 0),
        "billing": "",
    })
    return buf.getvalue()


# --------------------------------------------------------------------------- #
# Markdown (plain text)
# --------------------------------------------------------------------------- #
def build_markdown(
    start: date,
    end: date,
    results: list[ProviderResult],
    discovered: list[DiscoveredTool],
    subscriptions: list[Subscription] | None = None,
) -> str:
    subscriptions = subscriptions or []
    lines: list[str] = [f"# AI Consumption Report — {start} to {end}\n"]

    alerts = [r for r in results if not r.ok]
    if alerts:
        lines.append("## ⚠️ Connectivity alerts\n")
        for r in alerts:
            lines.append(f"- **{r.provider}**: {r.error}")
        lines.append("")

    grand_tokens = sum(r.total_tokens for r in results if r.ok)
    grand_cost = sum(r.total_cost_usd for r in results if r.ok)
    sub_cost = sum(s.monthly_usd or 0.0 for s in subscriptions if s.is_active)
    lines.append("## Summary\n")
    lines.append("| Provider | Total tokens | Total cost |")
    lines.append("|----------|-------------:|-----------:|")
    for r in results:
        if r.ok:
            lines.append(
                f"| {r.provider} | {r.total_tokens:,} | {_fmt_usd(r.total_cost_usd)} |"
            )
    lines.append(f"| **Usage total** | **{grand_tokens:,}** | **{_fmt_usd(grand_cost)}** |")
    lines.append(f"| Active subscriptions | — | {_fmt_usd(sub_cost)}/mo |")
    lines.append(f"| **Grand total** | — | **{_fmt_usd(grand_cost + sub_cost)}** |\n")

    lines.append("## Detail by tool\n")
    lines.append("| Provider | Tool | Description | Tokens (in/out) | Cost | Billing |")
    lines.append("|----------|------|-------------|----------------:|-----:|---------|")
    for prov, tool, desc, din, dout, cost, billing in _tool_rollup(results):
        lines.append(
            f"| {prov} | {tool} | {desc} | {din:,} / {dout:,} | {_fmt_usd(cost)} | {billing} |"
        )
    lines.append("")

    if subscriptions:
        lines.append("## Subscriptions (incl. cancelled)\n")
        lines.append("| Tool | Status | Plan | Monthly | Started | Cancelled |")
        lines.append("|------|--------|------|--------:|---------|-----------|")
        for s in subscriptions:
            lines.append(
                f"| {s.name} | {s.status} | {s.plan or '—'} | "
                f"{_fmt_usd(s.monthly_usd)} | {s.started or '—'} | {s.cancelled_on or '—'} |"
            )
        lines.append("")

    if discovered:
        lines.append("## 🔎 Discovered tools (not yet tracked)\n")
        lines.append("| Tool | Evidence | Tracked? |")
        lines.append("|------|----------|----------|")
        for t in discovered:
            lines.append(f"| {t.name} | {t.evidence} | {'yes' if t.configured else 'no'} |")
        lines.append("")

    lines.append("---\n")
    lines.append(f"_Generated by Consumption Agent. Window {start} → {end}._")
    return "\n".join(lines)


# --------------------------------------------------------------------------- #
# HTML dashboard
# --------------------------------------------------------------------------- #
_CSS = """
:root{--bg:#0f1221;--card:#1a1f37;--ink:#e9ecf5;--muted:#9aa3c0;--line:#2a3155;
--accent:#6c8cff;--good:#34d399;--warn:#fbbf24;--bad:#f87171;--chip:#252b4a;}
*{box-sizing:border-box}
body{margin:0;background:linear-gradient(160deg,#0c0f1d,#141831);color:var(--ink);
font-family:system-ui,-apple-system,Segoe UI,Roboto,Helvetica,Arial,sans-serif;line-height:1.5;}
.wrap{max-width:1040px;margin:0 auto;padding:32px 20px 64px;}
h1{font-size:26px;margin:0 0 4px} .sub{color:var(--muted);margin:0 0 24px}
h2{font-size:18px;margin:32px 0 12px;display:flex;align-items:center;gap:8px}
.cards{display:grid;grid-template-columns:repeat(auto-fit,minmax(180px,1fr));gap:14px}
.card{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 18px}
.card .label{color:var(--muted);font-size:12px;text-transform:uppercase;letter-spacing:.06em}
.card .value{font-size:26px;font-weight:700;margin-top:6px}
.card .value.cost{color:var(--good)}
.alert{background:rgba(248,113,113,.12);border:1px solid rgba(248,113,113,.5);
border-radius:12px;padding:12px 16px;margin:16px 0}
.alert b{color:var(--bad)}
table{width:100%;border-collapse:collapse;background:var(--card);border:1px solid var(--line);
border-radius:12px;overflow:hidden;font-size:14px}
th,td{padding:10px 12px;text-align:left;border-bottom:1px solid var(--line)}
th{background:#212747;color:var(--muted);font-weight:600;
text-transform:uppercase;font-size:11px;letter-spacing:.05em}
tr:last-child td{border-bottom:none}
td.num,th.num{text-align:right;font-variant-numeric:tabular-nums}
.bar-row{display:grid;grid-template-columns:200px 1fr 90px;gap:10px;align-items:center;margin:6px 0}
.bar-row .name{color:var(--muted);font-size:13px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bar{height:14px;border-radius:7px;background:linear-gradient(90deg,var(--accent),#9b7bff)}
.bar-row .amt{text-align:right;font-variant-numeric:tabular-nums;font-size:13px}
.chip{display:inline-block;padding:2px 9px;border-radius:999px;font-size:12px;font-weight:600}
.chip.active{background:rgba(52,211,153,.15);color:var(--good)}
.chip.cancelled{background:rgba(248,113,113,.15);color:var(--bad)}
.chip.trial{background:rgba(251,191,36,.15);color:var(--warn)}
.chip.yes{background:rgba(52,211,153,.15);color:var(--good)}
.chip.no{background:rgba(154,163,192,.18);color:var(--muted)}
.cancelled-row td{opacity:.62}
.foot{color:var(--muted);font-size:12px;margin-top:32px;border-top:1px solid var(--line);padding-top:14px}
code{background:var(--chip);padding:1px 6px;border-radius:6px;font-size:12px}
"""


def _esc(s) -> str:
    return html.escape(str(s))


# Known subscription statuses → CSS chip class. Anything else is rendered with
# the neutral "no" class so hostile config can't inject markup via class attrs.
_STATUS_CLASSES = {"active", "cancelled", "trial"}


def _status_class(status: str) -> str:
    s = (status or "").lower()
    return s if s in _STATUS_CLASSES else "no"


def _bar_chart(rows) -> str:
    """Horizontal cost bars for the top tools by spend."""
    items = sorted(rows, key=lambda r: r[5], reverse=True)[:8]
    if not items:
        return "<p class='sub'>No usage cost recorded for this period.</p>"
    top = max((r[5] for r in items), default=1) or 1
    out = []
    for prov, tool, _desc, _i, _o, cost, _b in items:
        pct = max(2, round(cost / top * 100))
        out.append(
            f"<div class='bar-row'><div class='name'>{_esc(prov)} · {_esc(tool)}</div>"
            f"<div class='bar' style='width:{pct}%'></div>"
            f"<div class='amt'>{_fmt_usd(cost)}</div></div>"
        )
    return "\n".join(out)


def build_html(
    start: date,
    end: date,
    results: list[ProviderResult],
    discovered: list[DiscoveredTool],
    subscriptions: list[Subscription] | None = None,
) -> str:
    subscriptions = subscriptions or []
    rows = _tool_rollup(results)
    grand_tokens = sum(r.total_tokens for r in results if r.ok)
    grand_cost = sum(r.total_cost_usd for r in results if r.ok)
    sub_cost = sum(s.monthly_usd or 0.0 for s in subscriptions if s.is_active)
    alerts = [r for r in results if not r.ok]
    n_untracked = sum(1 for t in discovered if not t.configured)

    p = []
    p.append("<!doctype html><html lang='en'><head><meta charset='utf-8'>")
    p.append("<meta name='viewport' content='width=device-width,initial-scale=1'>")
    p.append("<title>AI Consumption Report</title>")
    p.append(f"<style>{_CSS}</style></head><body><div class='wrap'>")
    p.append("<h1>AI Consumption Report</h1>")
    p.append(f"<p class='sub'>Reporting window {start} → {end}</p>")

    # Summary cards
    p.append("<div class='cards'>")
    p.append(f"<div class='card'><div class='label'>Total tokens</div>"
             f"<div class='value'>{grand_tokens:,}</div></div>")
    p.append(f"<div class='card'><div class='label'>Usage cost</div>"
             f"<div class='value cost'>{_fmt_usd(grand_cost)}</div></div>")
    p.append(f"<div class='card'><div class='label'>Subscriptions /mo</div>"
             f"<div class='value cost'>{_fmt_usd(sub_cost)}</div></div>")
    p.append(f"<div class='card'><div class='label'>Grand total</div>"
             f"<div class='value cost'>{_fmt_usd(grand_cost + sub_cost)}</div></div>")
    p.append(f"<div class='card'><div class='label'>Untracked tools</div>"
             f"<div class='value'>{n_untracked}</div></div>")
    p.append("</div>")

    # Alerts
    if alerts:
        p.append("<h2>⚠️ Connectivity alerts</h2>")
        for r in alerts:
            p.append(f"<div class='alert'><b>{_esc(r.provider)}</b> — {_esc(r.error)}</div>")

    # Cost chart
    p.append("<h2>💸 Cost by tool</h2>")
    p.append(_bar_chart(rows))

    # Detail table
    p.append("<h2>📊 Detail by tool</h2>")
    p.append("<table><thead><tr><th>Provider</th><th>Tool</th><th>Description</th>"
             "<th class='num'>Input</th><th class='num'>Output</th>"
             "<th class='num'>Cost</th><th>Billing</th></tr></thead><tbody>")
    for prov, tool, desc, din, dout, cost, billing in rows:
        p.append(f"<tr><td>{_esc(prov)}</td><td><b>{_esc(tool)}</b></td>"
                 f"<td>{_esc(desc)}</td><td class='num'>{din:,}</td>"
                 f"<td class='num'>{dout:,}</td><td class='num'>{_fmt_usd(cost)}</td>"
                 f"<td><code>{_esc(billing)}</code></td></tr>")
    if not rows:
        p.append("<tr><td colspan='7' class='sub'>No usage data for this period.</td></tr>")
    p.append("</tbody></table>")

    # Subscriptions (incl cancelled)
    if subscriptions:
        p.append("<h2>🧾 Subscriptions <span class='sub'>(incl. cancelled)</span></h2>")
        p.append("<table><thead><tr><th>Tool</th><th>Status</th><th>Plan</th>"
                 "<th class='num'>Monthly</th><th>Started</th><th>Cancelled</th>"
                 "<th>Notes</th></tr></thead><tbody>")
        for s in subscriptions:
            cls = "cancelled-row" if not s.is_active else ""
            chip = _status_class(s.status)
            p.append(f"<tr class='{cls}'><td><b>{_esc(s.name)}</b></td>"
                     f"<td><span class='chip {chip}'>{_esc(s.status)}</span></td>"
                     f"<td>{_esc(s.plan or '—')}</td>"
                     f"<td class='num'>{_fmt_usd(s.monthly_usd)}</td>"
                     f"<td>{_esc(s.started or '—')}</td>"
                     f"<td>{_esc(s.cancelled_on or '—')}</td>"
                     f"<td class='sub'>{_esc(s.notes or '')}</td></tr>")
        p.append("</tbody></table>")

    # Discovered tools
    if discovered:
        p.append("<h2>🔎 Discovered tools <span class='sub'>(found locally)</span></h2>")
        p.append("<table><thead><tr><th>Tool</th><th>Evidence</th>"
                 "<th>Tracked?</th></tr></thead><tbody>")
        for t in discovered:
            chip = "yes" if t.configured else "no"
            label = "tracked" if t.configured else "not tracked"
            p.append(f"<tr><td><b>{_esc(t.name)}</b></td><td>{_esc(t.evidence)}</td>"
                     f"<td><span class='chip {chip}'>{label}</span></td></tr>")
        p.append("</tbody></table>")

    p.append(f"<div class='foot'>Generated by Consumption Agent · window {start} → {end}. "
             "Usage cost from provider APIs; subscriptions are declared in config. "
             "Discovery is local-only and best-effort.</div>")
    p.append("</div></body></html>")
    return "".join(p)


# Backwards-compatible alias (older callers passed markdown in).
def markdown_to_html(md: str) -> str:  # pragma: no cover - legacy shim
    body = html.escape(md)
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>{_CSS}</style>"
            f"</head><body><div class='wrap'><pre>{body}</pre></div></body></html>")
