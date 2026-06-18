"""Core data models shared across providers and the report layer."""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date


@dataclass
class UsageRecord:
    """A single day's usage for one tool/model from one provider."""

    provider: str          # e.g. "anthropic"
    tool: str              # human-readable tool/model, e.g. "claude-opus-4"
    description: str       # what the tool is / what it was used for
    day: date              # the usage day (UTC)
    input_tokens: int = 0
    output_tokens: int = 0
    # USD cost for this record. None means "provider gave tokens but not cost".
    cost_usd: float | None = None
    # Free-form billing/account context (account id, workspace, invoice, plan).
    billing: dict = field(default_factory=dict)

    @property
    def total_tokens(self) -> int:
        return self.input_tokens + self.output_tokens


@dataclass
class ProviderResult:
    """Outcome of querying a single provider for a period."""

    provider: str
    ok: bool
    records: list[UsageRecord] = field(default_factory=list)
    # Populated when ok is False — surfaced as a connectivity alert.
    error: str | None = None

    @property
    def total_tokens(self) -> int:
        return sum(r.total_tokens for r in self.records)

    @property
    def total_cost_usd(self) -> float:
        return sum(r.cost_usd or 0.0 for r in self.records)


@dataclass
class DiscoveredTool:
    """An AI tool the discovery scanner found locally but may not be wired in."""

    name: str
    evidence: str          # how we know (env var name, config path, CLI, ...)
    configured: bool       # whether the agent already pulls usage for it


@dataclass
class Subscription:
    """A known AI subscription/tool, active or cancelled.

    Subscriptions can't always be read from an API, so they're declared in
    config. Cancelled ones are kept so the report shows the full picture of
    what you pay (or used to pay) for.
    """

    name: str
    status: str                       # "active" | "cancelled" | "trial"
    plan: str = ""                    # e.g. "Pro", "Team", "Plus"
    monthly_usd: float | None = None  # recurring cost, if known
    started: str = ""                 # YYYY-MM-DD
    cancelled_on: str = ""            # YYYY-MM-DD (for cancelled)
    notes: str = ""

    @property
    def is_active(self) -> bool:
        return self.status.lower() == "active"
