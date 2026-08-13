"""Tests for the Google Gemini provider."""
from __future__ import annotations

from datetime import date, datetime, timezone

import httpx
import pytest

from consumption_agent.providers import ALL_PROVIDERS
from consumption_agent.providers.gemini import GeminiProvider

START = date(2026, 6, 1)
END = date(2026, 6, 2)


def _epoch(d: date) -> int:
    return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())


def test_registered_in_registry():
    assert ALL_PROVIDERS.get("gemini") is GeminiProvider


def test_is_configured_reads_either_env(monkeypatch):
    monkeypatch.delenv("GEMINI_ADMIN_KEY", raising=False)
    monkeypatch.delenv("GOOGLE_API_KEY", raising=False)
    assert GeminiProvider({}).is_configured() is False

    monkeypatch.setenv("GOOGLE_API_KEY", "AIza-test")
    assert GeminiProvider({}).is_configured() is True


def test_fetch_parses_tokens_and_distributes_cost(monkeypatch):
    monkeypatch.setenv("GEMINI_ADMIN_KEY", "AIza-test")

    payload = {
        "data": [
            {
                "start_time": _epoch(START),
                "results": [
                    {
                        "model": "gemini-2.5-pro",
                        "input_tokens": 1000,
                        "output_tokens": 200,
                        "amount": {"value": 0.6},
                    },
                    {
                        "model": "gemini-2.5-flash",
                        "input_tokens": 3000,
                        "output_tokens": 0,
                        "amount": {"value": 0.0},
                    },
                ],
            }
        ],
        "has_more": False,
    }

    def fake_get(self, url, headers=None, params=None):
        assert headers["x-goog-api-key"] == "AIza-test"
        return httpx.Response(200, json=payload, request=httpx.Request("GET", url))

    monkeypatch.setattr(httpx.Client, "get", fake_get)

    res = GeminiProvider({}).fetch(START, END)
    assert res.ok is True
    assert res.total_tokens == 4200
    # 0.6 USD distributed across the day's records by token share (all on one day).
    assert round(res.total_cost_usd, 4) == 0.6
    tools = {r.tool for r in res.records}
    assert tools == {"gemini-2.5-pro", "gemini-2.5-flash"}


def test_fetch_returns_alert_on_error(monkeypatch):
    monkeypatch.setenv("GEMINI_ADMIN_KEY", "AIza-test")

    def boom(self, url, headers=None, params=None):
        raise httpx.ConnectError("dns failure")

    monkeypatch.setattr(httpx.Client, "get", boom)

    res = GeminiProvider({}).fetch(START, END)
    assert res.ok is False
    assert "dns failure" in res.error


def test_usage_url_override(monkeypatch):
    monkeypatch.setenv("GEMINI_ADMIN_KEY", "AIza-test")
    monkeypatch.setenv("GEMINI_USAGE_URL", "https://proxy.example/vertex/usage")
    seen = {}

    def fake_get(self, url, headers=None, params=None):
        seen["url"] = url
        return httpx.Response(
            200, json={"data": [], "has_more": False},
            request=httpx.Request("GET", url),
        )

    monkeypatch.setattr(httpx.Client, "get", fake_get)
    GeminiProvider({}).fetch(START, END)
    assert seen["url"] == "https://proxy.example/vertex/usage"
