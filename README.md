# Consumption Agent

Tracks **AI tool token consumption and cost** across your providers
(Claude / Anthropic, OpenAI / Codex, and more), then generates a
**monthly usage + billing report** and delivers it by email (SMS/WhatsApp
optional).

The reporting window starts **2026-06-01** and rolls forward each month.

---

## What it does

1. **Connects** to each provider's *admin usage & cost API* and pulls, per day:
   - tool/model description
   - token consumption (input / output / total)
   - cost in **USD**
   - billing/account context + timestamps
2. **Discovers** AI tools you may not have configured yet by scanning the local
   environment (env vars, CLI config files) and lists them in the report so you
   can decide whether to wire them in.
3. **Generates** a report (Markdown + HTML) covering the requested period.
4. **Delivers** the report (email by default; SMS/WhatsApp via Twilio optional).
5. **Alerts you** when a provider can't be reached or a credential is missing,
   so connectivity gaps are visible instead of silent.

It runs on a **monthly schedule** via GitHub Actions (cron, ~30th of each
month) — no always-on server required.

---

## Important reality check

Real token + USD data is only available where a provider exposes a
programmatic **admin usage/cost API**:

| Provider            | Token data | USD cost | API used |
|---------------------|:----------:|:--------:|----------|
| Anthropic (Claude)  | ✅ | ✅ | Admin Usage + Cost Report API (`sk-ant-admin…` key) |
| OpenAI (Codex/GPT)  | ✅ | ✅ | Org Usage + Costs API (admin key) |
| Google Gemini       | ⚠️ varies  | ⚠️ | Generative Language usage endpoint, or Vertex billing via a configurable URL (`GEMINI_USAGE_URL`) |
| GitHub Copilot      | ⚠️ partial | ❌ | Org/enterprise metrics API (requests/seats, not tokens) |
| Cursor / Windsurf   | ⚠️ varies  | ⚠️ | Team admin API where offered; otherwise subscription-only |

There is **no universal API** that auto-discovers every AI tool tied to your
identity. The discovery scanner only inspects the machine/environment it runs
in — it surfaces *candidates*, it cannot see your whole digital footprint.

---

## Quick start

```bash
# 1. Install
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt

# 2. Configure
cp .env.example .env          # fill in API keys + delivery creds
cp config/config.example.yaml config/config.yaml

# 3. Run a report for a period (defaults to the current month)
python -m consumption_agent report --start 2026-06-01 --end 2026-06-30

# 4. Just scan for tools you might not know about
python -m consumption_agent discover

# 5. Verify connectivity to every configured provider
python -m consumption_agent check

# 6. Launch the interactive web dashboard (see below)
python -m consumption_agent serve
```

---

## Web dashboard

An interactive **React + FastAPI** dashboard renders the same data the CLI
report uses: summary cards, a cost-by-tool chart, a sortable/filterable detail
table, subscriptions, discovered tools, and connectivity alerts.

**Architecture**

```
React SPA  ──fetch /api/report──▶  FastAPI (consumption_agent/api.py)
(frontend/)                          └── service.py ── providers / discovery / report.build_data
```

- `consumption_agent/api.py` — JSON API (`/api/health`, `/api/providers`, `/api/report?start=&end=`)
- `consumption_agent/service.py` — orchestration shared by the CLI and the API
- `consumption_agent/report.py::build_data` — single source of truth for the numbers
- `frontend/` — Vite + React app (no TypeScript, minimal deps)

**Run in development** (two processes, hot reload):

```bash
# Terminal 1 — backend API on :8000
python -m consumption_agent serve --reload

# Terminal 2 — Vite dev server on :5173 (proxies /api to :8000)
cd frontend && npm install && npm run dev
```

**Run in production** (single process — FastAPI serves the built SPA):

```bash
cd frontend && npm install && npm run build   # outputs frontend/dist/
cd .. && python -m consumption_agent serve     # open http://127.0.0.1:8000
```

The dashboard calls the live provider APIs, so it shows real data only when the
relevant keys are configured in `.env`; otherwise providers surface as
connectivity alerts. `frontend/node_modules/` and `frontend/dist/` are
git-ignored — build them as part of deploy.

**Frontend tests** (Vitest + Testing Library, jsdom):

```bash
cd frontend && npm install
npm test          # watch mode
npm run test:run  # single run (CI)
```

---

## CSV export

Every report is also written as CSV (`reports/report_<start>_<end>.csv`) for
spreadsheet import, alongside the Markdown and HTML. The dashboard has a
**Download CSV** button, and the API serves it directly:

```bash
curl -L "http://127.0.0.1:8000/api/report.csv?start=2026-06-01&end=2026-06-30" -o usage.csv
```

The CSV is derived from the same `report.build_data` snapshot as every other
artifact, so the numbers always match; a trailing `TOTAL` row reconciles with
the summary.

---

## Credentials needed

Set these in `.env` (never commit it — it's git-ignored):

| Variable | Purpose |
|----------|---------|
| `ANTHROPIC_ADMIN_KEY` | Anthropic Admin API key (`sk-ant-admin…`). Org **Settings → Admin keys**. |
| `OPENAI_ADMIN_KEY`    | OpenAI admin/org key with usage scope. |
| `GEMINI_ADMIN_KEY` / `GOOGLE_API_KEY` | Google Gemini credential (sent as `x-goog-api-key`). |
| `GEMINI_USAGE_URL`    | (optional) Override the Gemini usage endpoint (e.g. a Vertex/BigQuery billing proxy). |
| `GITHUB_TOKEN`        | (optional) For Copilot metrics. |
| `REPORT_EMAIL_TO`     | Where to send the report. |
| `SMTP_HOST` / `SMTP_PORT` / `SMTP_USER` / `SMTP_PASS` | Email delivery (or use SendGrid). |
| `SENDGRID_API_KEY`    | (optional) SendGrid instead of SMTP. |
| `TWILIO_ACCOUNT_SID` / `TWILIO_AUTH_TOKEN` / `TWILIO_FROM` | (optional) SMS / WhatsApp. |

If any required credential is missing or a provider is unreachable, the run
emits a **connectivity alert** (logged, and included at the top of the report)
so you know to fix the connection.

---

## Scheduled monthly run

`.github/workflows/monthly-report.yml` runs on cron `0 9 1 * *`
(09:00 UTC on the 1st) and reports the **previous calendar month**
(`consumption-agent report --last-month`), so the window is always a complete
month regardless of how many days each month has. Add the credentials above as
**repository secrets** (Settings → Secrets and variables → Actions).

A manual run (**Actions → Run workflow**) accepts optional `start`/`end`
inputs; they are validated as `YYYY-MM-DD` and passed as quoted arguments
(never interpolated into the shell).

---

## Project layout

```
consumption-agent/
├── consumption_agent/
│   ├── __main__.py        # CLI entrypoint
│   ├── cli.py             # report / discover / check / serve commands
│   ├── config.py          # env + yaml config loading
│   ├── models.py          # UsageRecord / ProviderResult dataclasses
│   ├── report.py          # aggregation + JSON/Markdown/HTML rendering
│   ├── service.py         # orchestration shared by CLI + web API
│   ├── api.py             # FastAPI app (JSON API + serves the SPA)
│   ├── discovery.py       # local AI-tool discovery scanner
│   ├── providers/         # one module per provider
│   └── delivery/          # email / sms / whatsapp channels
├── frontend/              # React + Vite dashboard
│   ├── index.html
│   ├── package.json
│   ├── vite.config.js
│   └── src/
│       ├── App.jsx
│       ├── api.js
│       └── components/    # SummaryCards, CostBarChart, DetailTable, …
├── config/config.example.yaml
├── .github/workflows/monthly-report.yml
└── tests/
```

## Security

- All secrets come from environment / GitHub secrets — never hardcoded.
- API keys are never written to the report or logs (masked).
- Repo should be **private**.
