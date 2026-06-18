"""Local AI-tool discovery.

Scans the environment for signs of AI tools the user may be using but hasn't
wired into the agent, across three signal types:

  1. environment variables (API keys / base URLs)
  2. config files & directories under $HOME
  3. installed command-line tools on PATH

This is best-effort and local-only — it surfaces *candidates* on the machine
it runs on. It cannot see tools tied to your identity elsewhere (browser-only
SaaS like some chat assistants leave no local trace).
"""
from __future__ import annotations

import os
import shutil
from pathlib import Path

from consumption_agent.models import DiscoveredTool

# Env-var fingerprints: substring (UPPER) -> friendly tool name.
_ENV_SIGNATURES = {
    "ANTHROPIC": "Anthropic / Claude",
    "OPENAI": "OpenAI / Codex / GPT",
    "OPENROUTER": "OpenRouter",
    "GROQ": "Groq",
    "MISTRAL": "Mistral",
    "COHERE": "Cohere",
    "GEMINI": "Google Gemini",
    "GOOGLE_API_KEY": "Google AI",
    "GOOGLE_GENAI": "Google Gemini",
    "VERTEX": "Google Vertex AI",
    "PERPLEXITY": "Perplexity",
    "GENSPARK": "Genspark",
    "MANUS": "Manus",
    "POE": "Poe",
    "HUGGINGFACE": "Hugging Face",
    "HF_TOKEN": "Hugging Face",
    "REPLICATE": "Replicate",
    "TOGETHER": "Together AI",
    "FIREWORKS": "Fireworks AI",
    "DEEPSEEK": "DeepSeek",
    "MOONSHOT": "Moonshot / Kimi",
    "QWEN": "Qwen",
    "DASHSCOPE": "Alibaba DashScope / Qwen",
    "XAI": "xAI / Grok",
    "GROK": "xAI / Grok",
    "AZURE_OPENAI": "Azure OpenAI",
    "AWS_BEDROCK": "AWS Bedrock",
    "BEDROCK": "AWS Bedrock",
    "STABILITY": "Stability AI",
    "ELEVENLABS": "ElevenLabs",
    "MIDJOURNEY": "Midjourney",
    "RUNWAY": "Runway",
    "SUNO": "Suno",
    "CURSOR": "Cursor",
    "WINDSURF": "Windsurf",
    "CODEIUM": "Codeium / Windsurf",
    "COPILOT": "GitHub Copilot",
    "TABNINE": "Tabnine",
    "SOURCEGRAPH": "Sourcegraph Cody",
    "CODY": "Sourcegraph Cody",
    "DEVIN": "Devin",
    "LANGCHAIN": "LangChain / LangSmith",
    "LANGSMITH": "LangSmith",
    "LLAMA_CLOUD": "LlamaIndex Cloud",
    "PINECONE": "Pinecone (vector DB)",
    "WEAVIATE": "Weaviate (vector DB)",
}

# Config-path fingerprints (relative to $HOME) -> friendly tool name.
_PATH_SIGNATURES = {
    ".codex": "OpenAI Codex CLI",
    ".claude": "Claude Code",
    ".claude.json": "Claude Code",
    ".cursor": "Cursor",
    ".config/github-copilot": "GitHub Copilot",
    ".config/Code/User/globalStorage/github.copilot": "GitHub Copilot",
    ".continue": "Continue",
    ".aider.conf.yml": "Aider",
    ".ollama": "Ollama",
    ".config/zed": "Zed AI",
    ".windsurf": "Windsurf",
    ".codeium": "Codeium / Windsurf",
    ".config/genspark": "Genspark",
    ".genspark": "Genspark",
    ".config/perplexity": "Perplexity",
    ".gemini": "Google Gemini CLI",
    ".config/gcloud": "Google Cloud / Vertex AI",
    ".cody": "Sourcegraph Cody",
    ".config/warp-terminal": "Warp AI",
    ".lmstudio": "LM Studio",
    ".cache/lm-studio": "LM Studio",
}

# CLI binaries on PATH -> friendly tool name.
_CLI_SIGNATURES = {
    "claude": "Claude Code (CLI)",
    "codex": "OpenAI Codex (CLI)",
    "aider": "Aider",
    "ollama": "Ollama",
    "cursor": "Cursor",
    "windsurf": "Windsurf",
    "cody": "Sourcegraph Cody",
    "genspark": "Genspark (CLI)",
    "gemini": "Google Gemini CLI",
    "llm": "Simon Willison's llm CLI",
    "sgpt": "Shell-GPT",
    "gh": "GitHub CLI (Copilot ext?)",
}


def discover(configured_providers: set[str]) -> list[DiscoveredTool]:
    found: dict[str, DiscoveredTool] = {}

    def add(name: str, evidence: str):
        configured = any(p in name.lower() for p in configured_providers)
        existing = found.get(name)
        if existing is None:
            found[name] = DiscoveredTool(name, evidence, configured)
        elif evidence not in existing.evidence:
            # Merge evidence so a tool found multiple ways shows all signals.
            existing.evidence = f"{existing.evidence}; {evidence}"

    # 1. Environment variables
    for var in os.environ:
        upper = var.upper()
        for sig, name in _ENV_SIGNATURES.items():
            if sig in upper:
                add(name, f"env var {var}")

    # 2. Config files / directories
    home = Path.home()
    for rel, name in _PATH_SIGNATURES.items():
        if (home / rel).exists():
            add(name, f"config ~/{rel}")

    # 3. Installed CLI tools
    for binary, name in _CLI_SIGNATURES.items():
        if shutil.which(binary):
            add(name, f"CLI `{binary}`")

    return sorted(found.values(), key=lambda t: t.name.lower())
