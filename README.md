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
```

---

## Credentials needed

Set these in `.env` (never commit it — it's git-ignored):

| Variable | Purpose |
|----------|---------|
| `ANTHROPIC_ADMIN_KEY` | Anthropic Admin API key (`sk-ant-admin…`). Org **Settings → Admin keys**. |
| `OPENAI_ADMIN_KEY`    | OpenAI admin/org key with usage scope. |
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

`.github/workflows/monthly-report.yml` runs on cron `0 9 30 * *`
(09:00 UTC on the 30th). Add the credentials above as
**repository secrets** (Settings → Secrets and variables → Actions).

Months without a 30th (February) are handled by an additional safety run on
the 1st that reports the *previous* month if it hasn't been reported yet.

---

## Project layout

```
consumption-agent/
├── consumption_agent/
│   ├── __main__.py        # CLI entrypoint
│   ├── cli.py             # report / discover / check commands
│   ├── config.py          # env + yaml config loading
│   ├── models.py          # UsageRecord / ProviderResult dataclasses
│   ├── report.py          # aggregation + Markdown/HTML rendering
│   ├── discovery.py       # local AI-tool discovery scanner
│   ├── providers/         # one module per provider
│   └── delivery/          # email / sms / whatsapp channels
├── config/config.example.yaml
├── .github/workflows/monthly-report.yml
└── tests/
```

## Security

- All secrets come from environment / GitHub secrets — never hardcoded.
- API keys are never written to the report or logs (masked).
- Repo should be **private**.
