"""Provider interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from datetime import date

from consumption_agent.models import ProviderResult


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
