"""Anthropic (Claude) provider.

Uses the Admin API usage & cost reports:
  GET https://api.anthropic.com/v1/organizations/usage_report/messages
  GET https://api.anthropic.com/v1/organizations/cost_report

Requires an Admin API key (sk-ant-admin...), set as ANTHROPIC_ADMIN_KEY.
Docs: https://docs.anthropic.com/en/api/admin-api/usage-cost
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import httpx

from consumption_agent.config import env
from consumption_agent.models import ProviderResult, UsageRecord
from consumption_agent.providers.base import Provider, distribute_costs, paginate

_BASE = "https://api.anthropic.com/v1/organizations"
_API_VERSION = "2023-06-01"


class AnthropicProvider(Provider):
    name = "anthropic"

    def is_configured(self) -> bool:
        return bool(env("ANTHROPIC_ADMIN_KEY"))

    def _headers(self) -> dict:
        return {
            "x-api-key": env("ANTHROPIC_ADMIN_KEY"),
            "anthropic-version": _API_VERSION,
        }

    def _iso(self, d: date) -> str:
        return datetime(d.year, d.month, d.day, tzinfo=timezone.utc).isoformat()

    def fetch(self, start: date, end: date) -> ProviderResult:
        try:
            usage = self._fetch_usage(start, end)
            self._merge_costs(usage, start, end)
            return ProviderResult(self.name, ok=True, records=list(usage.values()))
        except Exception as exc:  # noqa: BLE001 - surfaced as connectivity alert
            return ProviderResult(self.name, ok=False, error=str(exc))

    def _fetch_usage(self, start: date, end: date) -> dict[tuple, UsageRecord]:
        """Token usage bucketed by day + model."""
        records: dict[tuple, UsageRecord] = {}
        params = {
            "starting_at": self._iso(start),
            "ending_at": self._iso(end),
            "bucket_width": "1d",
            "group_by[]": "model",
        }
        with httpx.Client(timeout=60) as client:
            url = f"{_BASE}/usage_report/messages"
            for bucket in paginate(client, url, params, self._headers()):
                day = self._parse_day(bucket.get("starting_at"))
                for item in bucket.get("results", []):
                    model = item.get("model") or "unknown"
                    key = (day, model)
                    rec = records.get(key)
                    if rec is None:
                        rec = UsageRecord(
                            provider=self.name,
                            tool=model,
                            description=f"Anthropic Claude model: {model}",
                            day=day,
                        )
                        records[key] = rec
                    rec.input_tokens += int(item.get("uncached_input_tokens", 0))
                    rec.input_tokens += int(item.get("cache_read_input_tokens", 0))
                    rec.input_tokens += int(item.get("cache_creation_input_tokens", 0))
                    rec.output_tokens += int(item.get("output_tokens", 0))
        return records

    def _merge_costs(self, usage: dict, start: date, end: date) -> None:
        """Attach USD cost from the cost report, distributed by day."""
        params = {
            "starting_at": self._iso(start),
            "ending_at": self._iso(end),
            "bucket_width": "1d",
            "group_by[]": "description",
        }
        cost_by_day: dict[date, float] = {}
        with httpx.Client(timeout=60) as client:
            url = f"{_BASE}/cost_report"
            for bucket in paginate(client, url, params, self._headers()):
                day = self._parse_day(bucket.get("starting_at"))
                for item in bucket.get("results", []):
                    amount = float(item.get("amount", 0.0))
                    cost_by_day[day] = cost_by_day.get(day, 0.0) + amount

        distribute_costs(self.name, usage, cost_by_day, "anthropic_cost_report")

    @staticmethod
    def _parse_day(value: str | None) -> date:
        if not value:
            return date.today()
        return datetime.fromisoformat(value.replace("Z", "+00:00")).date()
