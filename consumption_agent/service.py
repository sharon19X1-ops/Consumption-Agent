"""Orchestration shared by the CLI and the web API.

Keeps the "run the providers, discover tools, assemble a report" logic in one
place so the CLI, the FastAPI endpoints, and tests all behave identically.
"""
from __future__ import annotations

import calendar
from datetime import date, datetime, timedelta

from consumption_agent import REPORTING_EPOCH
from consumption_agent.config import load_config, load_subscriptions
from consumption_agent.discovery import discover as discover_tools
from consumption_agent.models import ProviderResult
from consumption_agent.providers import ALL_PROVIDERS, build_enabled
from consumption_agent.report import build_data, build_html, build_markdown

_EPOCH = datetime.strptime(REPORTING_EPOCH, "%Y-%m-%d").date()


def default_window(today: date | None = None) -> tuple[date, date]:
    """The current calendar month, clamped to the reporting epoch."""
    today = today or date.today()
    start = today.replace(day=1)
    end = today.replace(day=calendar.monthrange(today.year, today.month)[1])
    return max(start, _EPOCH), end


def previous_month_window(today: date | None = None) -> tuple[date, date]:
    """The full calendar month *before* ``today`` (clamped to the epoch).

    Used by the scheduled job so a run on the 1st reports the month that just
    ended, regardless of how many days the months have.
    """
    today = today or date.today()
    first_this = today.replace(day=1)
    end = first_this - timedelta(days=1)        # last day of previous month
    start = end.replace(day=1)                   # first day of previous month
    return max(start, _EPOCH), end


def clamp_epoch(d: date) -> date:
    return max(d, _EPOCH)


def collect(start: date, end: date) -> list[ProviderResult]:
    """Fetch every configured provider for the window (never raises)."""
    config = load_config()
    return [p.fetch(start, end) for p in build_enabled(config)]


def run_report(start: date, end: date) -> dict:
    """Run all providers and return the structured JSON snapshot."""
    config = load_config()
    providers = build_enabled(config)
    results = [p.fetch(start, end) for p in providers]
    configured = {p.name for p in providers}
    discovered = discover_tools(configured)
    subscriptions = load_subscriptions(config)
    return build_data(start, end, results, discovered, subscriptions)


def render(start: date, end: date) -> tuple[dict, str, str]:
    """Return (data, markdown, html) for a window in a single pass."""
    config = load_config()
    providers = build_enabled(config)
    results = [p.fetch(start, end) for p in providers]
    configured = {p.name for p in providers}
    discovered = discover_tools(configured)
    subscriptions = load_subscriptions(config)
    data = build_data(start, end, results, discovered, subscriptions)
    md = build_markdown(start, end, results, discovered, subscriptions)
    html = build_html(start, end, results, discovered, subscriptions)
    return data, md, html


def provider_status() -> list[dict]:
    """Whether each known provider has credentials available."""
    config = load_config()
    out = []
    for name, cls in ALL_PROVIDERS.items():
        out.append({"provider": name, "configured": cls(config).is_configured()})
    return out
