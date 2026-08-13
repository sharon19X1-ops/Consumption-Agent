"""Tests for CSV export (build_csv + /api/report.csv)."""
from __future__ import annotations

import csv
import io
from datetime import date

from fastapi.testclient import TestClient

from consumption_agent import api, service
from consumption_agent.models import DiscoveredTool, ProviderResult, UsageRecord
from consumption_agent.report import build_csv, build_data

START = date(2026, 6, 1)
END = date(2026, 6, 30)


def _sample_data():
    rec = UsageRecord(
        provider="gemini",
        tool="gemini-2.5-pro",
        description="Google Gemini model: gemini-2.5-pro",
        day=START,
        input_tokens=1000,
        output_tokens=200,
        cost_usd=0.6,
        billing={"source": "gemini_usage_api"},
    )
    results = [ProviderResult("gemini", ok=True, records=[rec])]
    return build_data(START, END, results, [], [])


def test_build_csv_rows_and_total():
    text = build_csv(_sample_data())
    rows = list(csv.DictReader(io.StringIO(text)))

    # One tool row + one TOTAL row.
    assert rows[0]["provider"] == "gemini"
    assert rows[0]["tool"] == "gemini-2.5-pro"
    assert rows[0]["total_tokens"] == "1200"
    assert rows[0]["cost_usd"] == "0.6"

    total = rows[-1]
    assert total["provider"] == "TOTAL"
    assert total["total_tokens"] == "1200"


def test_build_csv_header_columns():
    text = build_csv(_sample_data())
    header = text.splitlines()[0]
    assert header == "provider,tool,description,input_tokens,output_tokens,total_tokens,cost_usd,billing"


def test_csv_endpoint(monkeypatch):
    monkeypatch.setattr(service, "run_report", lambda s, e: _sample_data())
    client = TestClient(api.app)

    r = client.get("/api/report.csv?start=2026-06-01&end=2026-06-30")
    assert r.status_code == 200
    assert r.headers["content-type"].startswith("text/csv")
    assert "attachment" in r.headers["content-disposition"]
    assert "consumption_2026-06-01_2026-06-30.csv" in r.headers["content-disposition"]
    assert "gemini-2.5-pro" in r.text
    assert r.text.splitlines()[-1].startswith("TOTAL")


def test_csv_endpoint_bad_date(monkeypatch):
    monkeypatch.setattr(service, "run_report", lambda s, e: _sample_data())
    client = TestClient(api.app)
    assert client.get("/api/report.csv?start=nope").status_code == 422
