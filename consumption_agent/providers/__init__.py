"""Provider plugins. Each knows how to fetch usage + cost for a date range."""
from __future__ import annotations

from consumption_agent.providers.anthropic import AnthropicProvider
from consumption_agent.providers.gemini import GeminiProvider
from consumption_agent.providers.openai import OpenAIProvider
from consumption_agent.providers.base import Provider

# Registry of available providers, keyed by config name.
ALL_PROVIDERS: dict[str, type[Provider]] = {
    "anthropic": AnthropicProvider,
    "openai": OpenAIProvider,
    "gemini": GeminiProvider,
}


def build_enabled(config: dict) -> list[Provider]:
    """Instantiate providers that have credentials available."""
    enabled: list[Provider] = []
    for name, cls in ALL_PROVIDERS.items():
        provider = cls(config)
        if provider.is_configured():
            enabled.append(provider)
    return enabled
