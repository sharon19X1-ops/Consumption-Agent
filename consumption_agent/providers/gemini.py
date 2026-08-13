"""Google Gemini provider.

Google does not expose a single, universal per-token usage+cost REST API the
way Anthropic and OpenAI do. Depending on how you access Gemini the numbers
live in different places:

  * **Gemini API (AI Studio keys)** — usage is reported through the
    Generative Language usage endpoint.
  * **Vertex AI** — usage/cost is in Cloud Billing / BigQuery billing export.

Rather than hard-code one, this provider fetches day-bucketed usage from a
configurable endpoint that returns the same shape the other providers use::

    {"data": [{"start_time": <epoch>, "results": [
        {"model": "gemini-2.5-pro",
         "input_tokens": 1234, "output_tokens": 567,
         "amount": {"value": 0.12}}          # optional
    ]}], "has_more": false}

Configure it with:
  * ``GEMINI_ADMIN_KEY`` (or ``GOOGLE_API_KEY``) — credential, sent as
    ``x-goog-api-key``.
  * ``GEMINI_USAGE_URL`` — override the endpoint (e.g. a Vertex/BigQuery proxy
    you expose). Defaults to the Generative Language usage path.

If the endpoint is unreachable or returns an error, ``fetch`` returns
``ok=False`` so the run surfaces a connectivity alert instead of crashing —
same contract as every other provider.
"""
from __future__ import annotations

from datetime import date, datetime, timezone

import httpx

from consumption_agent.config import env
from consumption_agent.models import ProviderResult, UsageRecord
from consumption_agent.providers.base import Provider, distribute_costs, paginate

_DEFAULT_URL = "https://generativelanguage.googleapis.com/v1beta/usage"


class GeminiProvider(Provider):
    name = "gemini"

    def _key(self) -> str | None:
        return env("GEMINI_ADMIN_KEY") or env("GOOGLE_API_KEY")

    def is_configured(self) -> bool:
        return bool(self._key())

    def _url(self) -> str:
        return env("GEMINI_USAGE_URL") or _DEFAULT_URL

    def _headers(self) -> dict:
        return {"x-goog-api-key": self._key()}

    @staticmethod
    def _ts(d: date) -> int:
        return int(datetime(d.year, d.month, d.day, tzinfo=timezone.utc).timestamp())

    def fetch(self, start: date, end: date) -> ProviderResult:
        try:
            usage, cost_by_day = self._fetch_usage(start, end)
            distribute_costs(self.name, usage, cost_by_day, "gemini_usage_api")
            return ProviderResult(self.name, ok=True, records=list(usage.values()))
        except Exception as exc:  # noqa: BLE001 - surfaced as connectivity alert
            return ProviderResult(self.name, ok=False, error=str(exc))

    def _fetch_usage(self, start: date, end: date):
        records: dict[tuple, UsageRecord] = {}
        cost_by_day: dict[date, float] = {}
        params = {
            "start_time": self._ts(start),
            "end_time": self._ts(end),
            "bucket_width": "1d",
            "limit": 31,
        }
        with httpx.Client(timeout=60) as client:
            for bucket in paginate(client, self._url(), params, self._headers()):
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
                            description=f"Google Gemini model: {model}",
                            day=day,
                        )
                        records[key] = rec
                    rec.input_tokens += int(item.get("input_tokens", 0))
                    rec.output_tokens += int(item.get("output_tokens", 0))
                    amount = item.get("amount") or {}
                    value = float(amount.get("value", 0.0)) if amount else 0.0
                    if value:
                        cost_by_day[day] = cost_by_day.get(day, 0.0) + value
        return records, cost_by_day
