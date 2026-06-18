"""Generate a sample report with mock data — no API keys required.

Usage:  python scripts/sample_report.py
Outputs reports/sample_report.md and .html
"""
from __future__ import annotations

import random
import sys
from datetime import date, timedelta
from pathlib import Path

# Allow running as `python scripts/sample_report.py` without installing.
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from consumption_agent.models import (
    DiscoveredTool,
    ProviderResult,
    Subscription,
    UsageRecord,
)
from consumption_agent.report import build_html, build_markdown

START = date(2026, 6, 1)
END = date(2026, 6, 30)

# (model, description, approx $/Mtok in, approx $/Mtok out)
ANTHROPIC_MODELS = [
    ("claude-opus-4", "Anthropic Claude model: claude-opus-4 (deep coding/agentic)", 15.0, 75.0),
    ("claude-sonnet-4", "Anthropic Claude model: claude-sonnet-4 (general dev)", 3.0, 15.0),
    ("claude-haiku-4", "Anthropic Claude model: claude-haiku-4 (fast/cheap tasks)", 0.8, 4.0),
]
OPENAI_MODELS = [
    ("gpt-5-codex", "OpenAI model: gpt-5-codex (Codex CLI coding agent)", 2.5, 10.0),
    ("gpt-5", "OpenAI model: gpt-5 (general)", 1.25, 10.0),
    ("o4-mini", "OpenAI model: o4-mini (cheap reasoning)", 0.55, 2.2),
]


def _make_records(provider, models, source, seed):
    rng = random.Random(seed)
    records = []
    day = START
    while day <= END:
        # Not every model used every day.
        for model, desc, in_rate, out_rate in models:
            if rng.random() < 0.55:
                day = day  # noqa: keep readable
                continue
            inp = rng.randint(20_000, 800_000)
            out = rng.randint(5_000, 250_000)
            cost = inp / 1_000_000 * in_rate + out / 1_000_000 * out_rate
            records.append(
                UsageRecord(
                    provider=provider,
                    tool=model,
                    description=desc,
                    day=day,
                    input_tokens=inp,
                    output_tokens=out,
                    cost_usd=round(cost, 4),
                    billing={"source": source, "currency": "USD",
                             "account": f"{provider}-org-001"},
                )
            )
        day += timedelta(days=1)
    return records


def main():
    anthropic = ProviderResult(
        "anthropic", ok=True,
        records=_make_records("anthropic", ANTHROPIC_MODELS, "anthropic_cost_report", 11),
    )
    openai = ProviderResult(
        "openai", ok=True,
        records=_make_records("openai", OPENAI_MODELS, "openai_costs_api", 22),
    )
    # GitHub Copilot bills per seat (not tokens); metrics API reports
    # seats/requests, so we record cost with zero tokens.
    copilot_seats = 5
    copilot = ProviderResult(
        "github_copilot", ok=True,
        records=[
            UsageRecord(
                provider="github_copilot",
                tool="copilot-business",
                description=f"GitHub Copilot Business — {copilot_seats} active seats "
                            "($19/seat/mo; seat-based, no token usage)",
                day=END,
                input_tokens=0,
                output_tokens=0,
                cost_usd=round(copilot_seats * 19.0, 2),
                billing={"source": "github_copilot_metrics_api", "currency": "USD",
                         "account": "github-org-001", "seats": copilot_seats},
            )
        ],
    )

    discovered = [
        DiscoveredTool("Anthropic / Claude", "env var ANTHROPIC_ADMIN_KEY", True),
        DiscoveredTool("OpenAI / Codex / GPT", "env var OPENAI_ADMIN_KEY", True),
        DiscoveredTool("Genspark", "config ~/.config/genspark; CLI `genspark`", False),
        DiscoveredTool("Cursor", "config ~/.cursor", False),
        DiscoveredTool("Google Gemini", "env var GEMINI_API_KEY", False),
        DiscoveredTool("Perplexity", "env var PERPLEXITY_API_KEY", False),
        DiscoveredTool("Ollama", "config ~/.ollama; CLI `ollama`", False),
    ]

    subscriptions = [
        Subscription("Claude Pro / Anthropic API", "active", "API + Pro", 20.0, "2026-03-01"),
        Subscription("ChatGPT Plus / OpenAI API", "active", "Plus + API", 20.0, "2026-02-15"),
        Subscription("Genspark", "active", "Plus", 24.99, "2026-05-10",
                     notes="AI super-agent — no usage API, tracked as subscription."),
        Subscription("Perplexity Pro", "trial", "Pro trial", 0.0, "2026-06-05",
                     notes="Trial ends 2026-07-05."),
        Subscription("Cursor", "cancelled", "Pro", 20.0, "2026-01-05",
                     cancelled_on="2026-05-20", notes="Switched to Claude Code."),
        Subscription("Midjourney", "cancelled", "Standard", 30.0, "2025-11-01",
                     cancelled_on="2026-04-30", notes="No longer needed."),
    ]

    results = [anthropic, openai, copilot]
    md = build_markdown(START, END, results, discovered, subscriptions)
    html = build_html(START, END, results, discovered, subscriptions)

    out = Path(__file__).resolve().parent.parent / "reports"
    out.mkdir(exist_ok=True)
    (out / "sample_report.md").write_text(md)
    (out / "sample_report.html").write_text(html)
    print(md)
    print(f"\n[written] reports/sample_report.md and reports/sample_report.html")


if __name__ == "__main__":
    main()
