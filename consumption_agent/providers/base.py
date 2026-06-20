"""Provider interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

import httpx

from consumption_agent.models import ProviderResult, UsageRecord

# Hard ceiling so a misbehaving API (has_more=true forever, or a repeated
# next_page token) can't hang report generation.
MAX_PAGES = 1000


class PaginationError(RuntimeError):
    """Raised when a usage/cost API fails to terminate pagination."""


def paginate(client: httpx.Client, url: str, params: dict, headers: dict,
             *, max_pages: int = MAX_PAGES):
    """Yield each ``data`` bucket across pages, guarding against non-termination.

    Stops when ``has_more``/``next_page`` is falsy. Raises PaginationError if a
    page token repeats or the page count exceeds ``max_pages`` — the caller
    catches it and surfaces ok=False.
    """
    seen: set = set()
    page = None
    count = 0
    while True:
        q = dict(params)
        if page:
            q["page"] = page
        resp = client.get(url, headers=headers, params=q)
        resp.raise_for_status()
        payload = resp.json()
        for bucket in payload.get("data", []):
            yield bucket
        count += 1
        if not (payload.get("has_more") and payload.get("next_page")):
            return
        page = payload["next_page"]
        if page in seen or count >= max_pages:
            raise PaginationError(
                f"pagination did not terminate (page={page!r}, pages={count})"
            )
        seen.add(page)


def distribute_costs(provider: str, usage: dict, cost_by_day: dict, source: str) -> None:
    """Attach each day's cost to that day's records, in place.

    Cost is split across records by token share. When a day has cost but no
    token-bearing records, the spend is kept as an explicit ``unallocated``
    record so totals (derived from records) are never under-reported.
    """
    for day, day_cost in cost_by_day.items():
        if not day_cost:
            continue
        day_records = [r for (d, _), r in usage.items() if d == day]
        total_tokens = sum(r.total_tokens for r in day_records)
        if day_records and total_tokens > 0:
            for r in day_records:
                share = r.total_tokens / total_tokens
                r.cost_usd = (r.cost_usd or 0.0) + day_cost * share
                r.billing.setdefault("currency", "USD")
                r.billing.setdefault("source", source)
        else:
            key = (day, "__unallocated__")
            rec = usage.get(key)
            if rec is None:
                rec = UsageRecord(
                    provider=provider,
                    tool="unallocated",
                    description=f"{provider} cost with no matching token usage",
                    day=day,
                    billing={"currency": "USD", "source": source},
                )
                usage[key] = rec
            rec.cost_usd = (rec.cost_usd or 0.0) + day_cost


class Provider(ABC):
    """Base class for a usage/cost data source.

    Implementations must never raise on network/credential failure: they
    return a ProviderResult with ok=False and an error message so the run
    can surface a connectivity alert instead of crashing.
    """

    name: str = "base"

    def __init__(self, config: dict):
        self.config = config

    @abstractmethod
    def is_configured(self) -> bool:
        """True if the credentials needed to query this provider are present."""

    @abstractmethod
    def fetch(self, start: date, end: date) -> ProviderResult:
        """Fetch usage records for [start, end] inclusive."""
