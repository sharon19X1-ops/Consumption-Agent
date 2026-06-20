# Adversarial Code Review — Manifest

**Project:** Consumption Agent — tracks AI tool token consumption & cost; CLI
report + monthly delivery + interactive web dashboard.
**Branch under review:** `claude/admiring-volta-x0dpad`
**Source snapshot in `full-source.patch`:** `8887d1c` (regenerated after round-3 fixes)
**Reviewer:** Codex (adversarial)

> **Round 3 status — all findings to date fixed** (latest `8887d1c`). See
> "Findings resolved" below. The patch and this manifest share the same SHA.

> Goal: try to break this. Find correctness bugs, security holes, injection,
> path traversal, unhandled errors, money-math mistakes, and unsafe handling of
> secrets. Assume inputs (dates, provider API payloads, env, config) are hostile.

---

## Findings resolved (round 1 → fixed in `267b524`)

| ID | Finding | Fix | Test |
|----|---------|-----|------|
| P1 | Workflow shell injection via dispatch inputs | Inputs via `env:`, validated `YYYY-MM-DD`, passed as quoted argv; CLI also rejects bad dates | `test_cli_rejects_bad_date` |
| P1 | SPA catch-all path traversal (`api.py`) | `safe_static_path()` resolves + requires `is_relative_to(dist)` | `test_safe_static_path_*` |
| P1 | Scheduled run reported wrong/incomplete month | Single cron on the 1st + `report --last-month` (`previous_month_window`) | `test_previous_month_window_basic` |
| P1 | Cost dropped when no matching token rows | `distribute_costs()` keeps an `unallocated` record; totals reconcile | `test_distribute_costs_*` |
| P2 | Unbounded pagination could hang | shared `paginate()` with repeated-page + `MAX_PAGES` guard → `ok=False` | `test_paginate_*` |
| P2 | Unescaped status in HTML `class` attr | `_status_class()` whitelist (`active/cancelled/trial`, else `no`) | `test_status_class_whitelist`, `test_build_html_no_class_breakout` |

### Round 3 (fixed in `8887d1c`)

| ID | Finding | Fix | Test |
|----|---------|-----|------|
| P2 | `App.jsx` UTC date shift in month defaults | Format from local date parts (no `toISOString`) | (code-review; no JS runner) |
| P3 | SPA fallback masked unknown `/api/*` as 200 HTML | Dedicated `/api/{path:path}` 404 before SPA fallback | `test_api_unknown_path_404s` |
| P3 | Partial dispatch input failed validation | Workflow builds args conditionally (start-only/end-only allowed) | `test_cli_accepts_start_only` |

Full suite: **24 tests passing** (`pip install -r requirements.txt && python -m pytest -q`).

---

## How to read this package

- **`full-source.patch`** — the complete reviewable source as one unified diff
  (empty tree → `267b524`), so you can review without cloning. ~3,000 lines.
- **`file-tree.txt`** — flat inventory of every file in review scope.
- This manifest — per-file locations + the specific things to attack.

## How to build / run / test (to reproduce findings)

```bash
# Backend
pip install -r requirements.txt
python -m pytest -q                       # 9 tests

# Frontend
cd frontend && npm install && npm run build   # outputs frontend/dist/
cd .. && python -m consumption_agent serve     # http://127.0.0.1:8000

# Dev (hot reload): backend `serve --reload` + `cd frontend && npm run dev`
```

---

## Review scope & per-file focus

### Backend — Python (`consumption_agent/`)

| File | Purpose | Adversarial focus |
|------|---------|-------------------|
| `api.py` | FastAPI app: JSON API + serves the SPA | **Path traversal** in the `/{path:path}` SPA catch-all (`FileResponse(_FRONTEND_DIST / path)` — can `..%2f` escape `dist/`?); route ordering vs `/api/*`; CORS origins; unvalidated query → 422 paths; does the catch-all shadow `/api` 404s? |
| `service.py` | Orchestration shared by CLI + API | Does `run_report` ever raise (it shouldn't — providers must return `ok=False`)? Epoch clamping correctness; duplicated fetch logic vs `render`/`collect` (DRY/consistency). |
| `report.py` | `build_data` / `build_markdown` / `build_html` | **Money math**: cost distribution by token share; rounding (`round` half-even) drift between summary and rows; division by zero (`total or 1`); HTML escaping in `build_html` (XSS via provider/model/description/billing/notes); does `build_data` escape? (consumed by React — verify no `dangerouslySetInnerHTML`). |
| `providers/anthropic.py` | Anthropic admin usage+cost API | Pagination loop termination (`next_page`/`has_more`); cost-by-day distribution when tokens are 0; timezone handling (`_iso`, `_parse_day`); exceptions fully caught → `ok=False`. |
| `providers/openai.py` | OpenAI org usage+costs API | Same as above; `_paginate` infinite-loop risk; timestamp math; nested `amount.value` parsing. |
| `providers/base.py` | Provider ABC | Contract: "never raise on network/credential failure" — verify both providers honor it. |
| `config.py` | env + YAML merge | `yaml.safe_load` (not `load`); **secret masking** in `mask()` (off-by-one leakage for short keys?); env precedence over YAML. |
| `discovery.py` | Local AI-tool scanner | Reads env/config paths — any command execution? Symlink/path issues? Information disclosure of evidence strings. |
| `cli.py` | `report`/`discover`/`check`/`serve` | `serve` import guard; date parsing (`strptime` can raise — unhandled in `report`?); writes under `reports/`. |
| `delivery/email.py`, `delivery/sms.py` | Email/SMS channels | Secrets in logs; `raise_for_status` surfaces; header/content injection via subject. |
| `models.py` | Dataclasses | Defaults, `cost_usd=None` semantics. |

### Frontend — React + Vite (`frontend/`)

| File | Purpose | Adversarial focus |
|------|---------|-------------------|
| `src/App.jsx` | Top-level state, data fetch | Error states; race conditions on rapid "Run report"; missing-field crashes if API shape changes; `useEffect` deps. |
| `src/api.js` | fetch client | Error-body parsing; same-origin assumptions; no auth (intended?). |
| `src/components/DetailTable.jsx` | Sortable/filterable table | Sort stability/`localeCompare` on numbers; filter perf; `key={i}` correctness. |
| `src/components/CostBarChart.jsx` | CSS bar chart | `Math.max(...[])` → `-Infinity` guard; negative cost; division by zero. |
| `src/components/*.jsx` | Cards/alerts/tables | **XSS**: all values rendered as JSX text (no `dangerouslySetInnerHTML`) — confirm. Null/undefined fields. |
| `vite.config.js` | dev proxy + build | Proxy only affects dev; build output path. |

### Tests (`tests/`)
- `test_api.py` — endpoints, validation, data-shape/totals (providers monkeypatched, no network).
- `test_report.py` — existing report rendering.
- **Gaps to flag:** no test for SPA catch-all path traversal; no provider-pagination test; no XSS-escaping assertion in `build_html`.

### Config / build
- `pyproject.toml`, `requirements.txt` — pinned floors only (`>=`); supply-chain note.
- `.github/workflows/monthly-report.yml` — secret usage (`GH_METRICS_TOKEN`).
- `.env.example`, `config/config.example.yaml` — no real secrets committed.

---

## Top suspicions to prioritize

1. **`api.py` SPA catch-all path traversal** — `/{path:path}` + `FileResponse(_FRONTEND_DIST / path)`. Can a crafted path read files outside `frontend/dist/`?
2. **Cost distribution rounding** in `report.py` / providers — summary total vs per-tool sums may not reconcile to the cent.
3. **`build_html` XSS** — provider-controlled strings (model names, descriptions, billing `source`) are interpolated into HTML; verify `_esc()` covers every sink.
4. **Provider pagination loops** — confirm guaranteed termination on malformed `has_more`/`next_page`.
5. **No authn/authz on the API** — `/api/report` triggers live provider calls; is that acceptable for the deployment model?
