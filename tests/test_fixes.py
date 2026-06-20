"""Regression tests for the adversarial-review fixes."""
from __future__ import annotations

from datetime import date
from pathlib import Path

import httpx
import pytest

from consumption_agent.api import safe_static_path
from consumption_agent.models import UsageRecord
from consumption_agent.providers.base import (
    MAX_PAGES,
    PaginationError,
    distribute_costs,
    paginate,
)
from consumption_agent.report import _status_class, build_html
from consumption_agent.service import previous_month_window


# --- P1-2: SPA path traversal -------------------------------------------- #
def test_safe_static_path_allows_real_file(tmp_path: Path):
    (tmp_path / "index.html").write_text("ok")
    assert safe_static_path(tmp_path, "index.html") == (tmp_path / "index.html").resolve()


def test_safe_static_path_blocks_traversal(tmp_path: Path):
    base = tmp_path / "dist"
    base.mkdir()
    (tmp_path / "secret.env").write_text("SECRET=1")
    assert safe_static_path(base, "../secret.env") is None
    assert safe_static_path(base, "../../etc/passwd") is None
    assert safe_static_path(base, "nope.js") is None


# --- P2-6: status class injection ---------------------------------------- #
def test_status_class_whitelist():
    assert _status_class("active") == "active"
    assert _status_class("ACTIVE") == "active"
    assert _status_class("weird' onclick='alert(1)") == "no"


def test_build_html_no_class_breakout():
    from consumption_agent.models import Subscription

    subs = [Subscription("Evil", "x' onclick='alert(1)", "Pro", 1.0, "2026-01-01")]
    html = build_html(date(2026, 6, 1), date(2026, 6, 30), [], [], subs)
    assert "onclick" not in html.split("Notes")[0]  # not injected via class attr
    assert "class='chip no'" in html


# --- P1-4: cost allocation / unallocated --------------------------------- #
def test_distribute_costs_by_token_share():
    day = date(2026, 6, 1)
    usage = {
        (day, "a"): UsageRecord("openai", "a", "", day, input_tokens=100, output_tokens=0),
        (day, "b"): UsageRecord("openai", "b", "", day, input_tokens=300, output_tokens=0),
    }
    distribute_costs("openai", usage, {day: 8.0}, "openai_costs_api")
    assert usage[(day, "a")].cost_usd == pytest.approx(2.0)
    assert usage[(day, "b")].cost_usd == pytest.approx(6.0)


def test_distribute_costs_keeps_unallocated_when_no_tokens():
    day = date(2026, 6, 1)
    usage: dict = {}  # cost with no token rows at all
    distribute_costs("openai", usage, {day: 5.0}, "openai_costs_api")
    total = sum(r.cost_usd or 0.0 for r in usage.values())
    assert total == pytest.approx(5.0)  # spend not dropped
    assert any(r.tool == "unallocated" for r in usage.values())


def test_distribute_costs_zero_token_records_not_dropped():
    day = date(2026, 6, 1)
    usage = {(day, "x"): UsageRecord("openai", "x", "", day)}  # zero tokens
    distribute_costs("openai", usage, {day: 3.0}, "openai_costs_api")
    assert sum(r.cost_usd or 0.0 for r in usage.values()) == pytest.approx(3.0)


# --- P2-5: pagination guard ---------------------------------------------- #
def test_paginate_raises_on_repeated_page():
    def handler(request):
        # Always claims more, with the same next_page token → would loop forever.
        return httpx.Response(200, json={"data": [{"n": 1}], "has_more": True,
                                         "next_page": "SAME"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    with pytest.raises(PaginationError):
        list(paginate(client, "http://x/usage", {}, {}, max_pages=MAX_PAGES))


def test_paginate_terminates_normally():
    pages = [
        {"data": [{"n": 1}], "has_more": True, "next_page": "p2"},
        {"data": [{"n": 2}], "has_more": False},
    ]
    state = {"i": 0}

    def handler(request):
        body = pages[state["i"]]
        state["i"] += 1
        return httpx.Response(200, json=body)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    buckets = list(paginate(client, "http://x/usage", {}, {}))
    assert [b["n"] for b in buckets] == [1, 2]


# --- P1-3: previous-month window ----------------------------------------- #
def test_previous_month_window_basic():
    assert previous_month_window(date(2026, 8, 1)) == (date(2026, 7, 1), date(2026, 7, 31))
    # 31-day month boundary: a run on Sep 1 covers all of August.
    assert previous_month_window(date(2026, 9, 1)) == (date(2026, 8, 1), date(2026, 8, 31))
    # February (post-epoch year, so the epoch clamp doesn't apply).
    assert previous_month_window(date(2027, 3, 1)) == (date(2027, 2, 1), date(2027, 2, 28))


# --- P1-1 (defense in depth): CLI rejects malformed dates ---------------- #
def test_cli_rejects_bad_date():
    from click.testing import CliRunner

    from consumption_agent.cli import cli

    result = CliRunner().invoke(cli, ["report", "--start", "$(whoami)", "--no-send"])
    assert result.exit_code != 0
    assert "not a valid date" in result.output


# --- Round 3 P3: unknown /api/* paths 404 (not SPA fallback) ------------- #
def test_api_unknown_path_404s():
    from fastapi.testclient import TestClient

    from consumption_agent import api as api_module

    client = TestClient(api_module.app)
    # Must 404 (never fall through to the SPA index.html with a 200).
    r = client.get("/api/typo")
    assert r.status_code == 404
    assert "<div id" not in r.text
    assert client.get("/api/health").status_code == 200

    # When the SPA is built, a non-API route still serves the shell.
    if api_module._FRONTEND_DIST.exists():  # noqa: SLF001
        spa = client.get("/dashboard")
        assert spa.status_code == 200 and "root" in spa.text


# --- Round 3 P3: a single dispatch input is allowed --------------------- #
def test_cli_accepts_start_only(tmp_path, monkeypatch):
    from click.testing import CliRunner

    import consumption_agent.cli as cli_module

    monkeypatch.setattr(cli_module, "_REPORTS_DIR", tmp_path)
    result = CliRunner().invoke(
        cli_module.cli, ["report", "--start", "2026-06-05", "--no-send"]
    )
    assert result.exit_code == 0, result.output
    assert "Reporting window: 2026-06-05" in result.output

