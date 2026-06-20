from datetime import date

from consumption_agent.models import (
    DiscoveredTool,
    ProviderResult,
    Subscription,
    UsageRecord,
)
from consumption_agent.report import build_html, build_markdown


def _sample_results():
    rec = UsageRecord(
        provider="anthropic",
        tool="claude-opus-4",
        description="Anthropic Claude model: claude-opus-4",
        day=date(2026, 6, 1),
        input_tokens=1000,
        output_tokens=500,
        cost_usd=0.42,
        billing={"source": "anthropic_cost_report", "currency": "USD"},
    )
    ok = ProviderResult("anthropic", ok=True, records=[rec])
    bad = ProviderResult("openai", ok=False, error="401 Unauthorized")
    return [ok, bad]


def test_totals():
    ok, bad = _sample_results()
    assert ok.total_tokens == 1500
    assert round(ok.total_cost_usd, 2) == 0.42
    assert bad.total_tokens == 0


def _subs():
    return [
        Subscription("Genspark", "active", "Plus", 24.99, "2026-05-10"),
        Subscription("Cursor", "cancelled", "Pro", 20.0, "2026-01-05",
                     cancelled_on="2026-05-20"),
    ]


def test_markdown_has_sections_and_alert():
    results = _sample_results()
    discovered = [DiscoveredTool("Cursor", "config ~/.cursor", False)]
    md = build_markdown(date(2026, 6, 1), date(2026, 6, 30), results, discovered, _subs())
    assert "AI Consumption Report" in md
    assert "Connectivity alerts" in md          # openai failed
    assert "401 Unauthorized" in md
    assert "claude-opus-4" in md
    assert "1,000 / 500" in md
    assert "Discovered tools" in md
    assert "Subscriptions" in md
    assert "Genspark" in md
    assert "cancelled" in md                     # Cursor cancelled


def test_html_dashboard_renders():
    results = _sample_results()
    discovered = [DiscoveredTool("Genspark", "CLI `genspark`", False)]
    html = build_html(date(2026, 6, 1), date(2026, 6, 30), results, discovered, _subs())
    assert "<!doctype html>" in html
    assert "AI Consumption Report" in html
    assert "Cost by tool" in html                # chart section
    assert "chip cancelled" in html              # cancelled styling applied
    assert "Genspark" in html
    assert "401 Unauthorized" in html            # alert surfaced in UI
