"""OpenAI (Codex / GPT) provider.

Uses the organization Usage + Costs API:
  GET https://api.openai.com/v1/organizations/usage/completions
  GET https://api.openai.com/v1/organizations/costs

Requires an admin key with usage scope, set as OPENAI_ADMIN_KEY.
Docs: https://platform.openai.com/docs/api-reference/usage
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import httpx

from consumption_agent.config import env
from consumption_agent.models import ProviderResult, UsageRecord
from consumption_agent.providers.base import Provider

_BASE = "https://api.openai.com/v1/organizations"


class OpenAIProvider(Provider):
    name = "openai"

    def is_configured(self) -> bool:
        return bool(env("OPENAI_ADMIN_KEY"))

    def _headers(self) -> dict:
        return {"Authorization": f"Bearer {env('OPENAI_ADMIN_KEY')}"}

    @staticmethod
    def _ts(d: date) -> int:
        return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())

    def fetch(self, start: date, end: date) -> ProviderResult:
        try:
            usage = self._fetch_usage(start, end)
            self._merge_costs(usage, start, end)
            return ProviderResult(self.name, ok=True, records=list(usage.values()))
        except Exception as exc:  # noqa: BLE001 - surfaced as connectivity alert
            return ProviderResult(self.name, ok=False, error=str(exc))

    def _paginate(self, client: httpx.Client, path: str, params: dict):
        url = f"{_BASE}/{path}"
        page = None
        while True:
            q = dict(params)
            if page:
                q["page"] = page
            resp = client.get(url, headers=self._headers(), params=q)
            resp.raise_for_status()
            payload = resp.json()
            for bucket in payload.get("data", []):
                yield bucket
            if payload.get("has_more") and payload.get("next_page"):
                page = payload["next_page"]
            else:
                break

    def _fetch_usage(self, start: date, end: date) -> dict[tuple, UsageRecord]:
        records: dict[tuple, UsageRecord] = {}
        params = {
            "start_time": self._ts(start),
            "end_time": self._ts(end),
            "bucket_width": "1d",
            "group_by[]": "model",
            "limit": 31,
        }
        with httpx.Client(timeout=60) as client:
            for bucket in self._paginate(client, "usage/completions", params):
                day = datetime.fromtimestamp(
                    bucket.get("start_time", 0), tz=timezone.utc
                ).date()
                for item in bucket.get("results", []):
                    model = item.get("model") or "unknown"
                    key = (day, model)
                    rec = records.get(key)
                    if rec is None:
                        rec = UsageRecord(
                            provider=self.name,
                            tool=model,
                            description=f"OpenAI model: {model}",
                            day=day,
                        )
                        records[key] = rec
                    rec.input_tokens += int(item.get("input_tokens", 0))
                    rec.output_tokens += int(item.get("output_tokens", 0))
        return records

    def _merge_costs(self, usage: dict, start: date, end: date) -> None:
        params = {
            "start_time": self._ts(start),
            "end_time": self._ts(end),
            "bucket_width": "1d",
            "limit": 31,
        }
        cost_by_day: dict[date, float] = {}
        with httpx.Client(timeout=60) as client:
            for bucket in self._paginate(client, "costs", params):
                day = datetime.fromtimestamp(
                    bucket.get("start_time", 0), tz=timezone.utc
                ).date()
                for item in bucket.get("results", []):
                    amount = float((item.get("amount") or {}).get("value", 0.0))
                    cost_by_day[day] = cost_by_day.get(day, 0.0) + amount

        for day, day_cost in cost_by_day.items():
            day_records = [r for (d, _), r in usage.items() if d == day]
            total = sum(r.total_tokens for r in day_records) or 1
            for r in day_records:
                share = r.total_tokens / total
                r.cost_usd = (r.cost_usd or 0.0) + day_cost * share
                r.billing.setdefault("currency", "USD")
                r.billing.setdefault("source", "openai_costs_api")
