"""Tests for the web API and the JSON data layer."""
from __future__ import annotations

from datetime import date

import pytest
from fastapi.testclient import TestClient

from consumption_agent import api, service
from consumption_agent.models import (
    DiscoveredTool,
    ProviderResult,
    Subscription,
    UsageRecord,
)
from consumption_agent.report import build_data

START = date(2026, 6, 1)
END = date(2026, 6, 30)


def _sample_results():
    rec = UsageRecord(
        provider="anthropic",
        tool="claude-opus-4",
        description="deep coding",
        day=START,
        input_tokens=1000,
        output_tokens=200,
        cost_usd=12.5,
        billing={"source": "anthropic_cost_report"},
    )
    ok = ProviderResult("anthropic", ok=True, records=[rec])
    failed = ProviderResult("github_copilot", ok=False, error="403 Forbidden")
    return [ok, failed]


def test_build_data_shape_and_totals():
    results = _sample_results()
    discovered = [DiscoveredTool("Gemini", "env GEMINI_API_KEY", False)]
    subs = [Subscription("Claude Pro", "active", "Pro", 20.0, "2026-03-01")]

    data = build_data(START, END, results, discovered, subs)

    assert data["window"] == {"start": "2026-06-01", "end": "2026-06-30"}
    assert data["summary"]["usage_tokens"] == 1200
    assert data["summary"]["usage_cost_usd"] == 12.5
    assert data["summary"]["subscriptions_monthly_usd"] == 20.0
    assert data["summary"]["grand_total_usd"] == 32.5
    assert data["summary"]["untracked_tools"] == 1
    # Failed provider surfaces as an alert, not in the rollup.
    assert data["alerts"] == [{"provider": "github_copilot", "error": "403 Forbidden"}]
    assert data["tools"][0]["tool"] == "claude-opus-4"
    assert data["cost_by_tool"][0]["cost_usd"] == 12.5


@pytest.fixture
def client(monkeypatch):
    # Don't hit real provider APIs in tests.
    monkeypatch.setattr(
        service,
        "run_report",
        lambda s, e: build_data(
            s, e, _sample_results(), [DiscoveredTool("Gemini", "env", False)], []
        ),
    )
    return TestClient(api.app)


def test_health(client):
    r = client.get("/api/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_providers(client):
    r = client.get("/api/providers")
    assert r.status_code == 200
    names = {p["provider"] for p in r.json()["providers"]}
    assert {"anthropic", "openai"} <= names


def test_report_ok(client):
    r = client.get("/api/report?start=2026-06-01&end=2026-06-30")
    assert r.status_code == 200
    body = r.json()
    assert body["summary"]["usage_tokens"] == 1200
    assert body["alerts"][0]["provider"] == "github_copilot"


def test_report_bad_date(client):
    assert client.get("/api/report?start=not-a-date").status_code == 422


def test_report_end_before_start(client):
    r = client.get("/api/report?start=2026-06-30&end=2026-06-01")
    assert r.status_code == 422
