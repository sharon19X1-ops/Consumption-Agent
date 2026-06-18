"""Local AI-tool discovery.

Scans the environment + common config locations for signs of AI tools the
user may be using but hasn't wired into the agent. This is best-effort and
local-only — it cannot see tools tied to your identity elsewhere.
"""
from __future__ import annotations

import os
from pathlib import Path

from consumption_agent.models import DiscoveredTool

# Env-var fingerprints: substring -> friendly tool name.
_ENV_SIGNATURES = {
    "ANTHROPIC": "Anthropic / Claude",
    "OPENAI": "OpenAI / Codex / GPT",
    "OPENROUTER": "OpenRouter",
    "GROQ": "Groq",
    "MISTRAL": "Mistral",
    "COHERE": "Cohere",
    "GEMINI": "Google Gemini",
    "GOOGLE_API_KEY": "Google AI",
    "PERPLEXITY": "Perplexity",
    "HUGGINGFACE": "Hugging Face",
    "HF_TOKEN": "Hugging Face",
    "REPLICATE": "Replicate",
    "TOGETHER": "Together AI",
    "DEEPSEEK": "DeepSeek",
    "XAI": "xAI / Grok",
    "AZURE_OPENAI": "Azure OpenAI",
    "CURSOR": "Cursor",
    "COPILOT": "GitHub Copilot",
}

# Config-path fingerprints (relative to home): path -> friendly tool name.
_PATH_SIGNATURES = {
    ".codex": "OpenAI Codex CLI",
    ".claude": "Claude Code",
    ".claude.json": "Claude Code",
    ".cursor": "Cursor",
    ".config/github-copilot": "GitHub Copilot",
    ".continue": "Continue",
    ".aider.conf.yml": "Aider",
    ".ollama": "Ollama",
    ".config/zed": "Zed AI",
}


def discover(configured_providers: set[str]) -> list[DiscoveredTool]:
    found: dict[str, DiscoveredTool] = {}

    def add(name: str, evidence: str):
        configured = any(p in name.lower() for p in configured_providers)
        if name not in found:
            found[name] = DiscoveredTool(name, evidence, configured)

    for var in os.environ:
        upper = var.upper()
        for sig, name in _ENV_SIGNATURES.items():
            if sig in upper:
                add(name, f"env var {var}")

    home = Path.home()
    for rel, name in _PATH_SIGNATURES.items():
        if (home / rel).exists():
            add(name, f"config path ~/{rel}")

    return sorted(found.values(), key=lambda t: t.name)
