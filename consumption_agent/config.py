"""Configuration: merge environment variables with optional YAML config."""
from __future__ import annotations

import os
from pathlib import Path

import yaml
from dotenv import load_dotenv

_REPO_ROOT = Path(__file__).resolve().parent.parent


def load_config() -> dict:
    """Load .env then config/config.yaml. Env vars win for secrets."""
    load_dotenv(_REPO_ROOT / ".env")

    cfg_path = _REPO_ROOT / "config" / "config.yaml"
    config: dict = {}
    if cfg_path.exists():
        config = yaml.safe_load(cfg_path.read_text()) or {}

    config.setdefault("providers", {})
    config.setdefault("delivery", {})
    config.setdefault("subscriptions", [])
    return config


def load_subscriptions(config: dict) -> list:
    """Build Subscription objects from config (active + cancelled)."""
    from consumption_agent.models import Subscription

    subs = []
    for raw in config.get("subscriptions", []) or []:
        subs.append(
            Subscription(
                name=raw.get("name", "unknown"),
                status=raw.get("status", "active"),
                plan=raw.get("plan", ""),
                monthly_usd=raw.get("monthly_usd"),
                started=raw.get("started", ""),
                cancelled_on=raw.get("cancelled_on", ""),
                notes=raw.get("notes", ""),
            )
        )
    return subs


def env(name: str, default: str | None = None) -> str | None:
    val = os.environ.get(name, default)
    return val.strip() if isinstance(val, str) else val


def mask(secret: str | None) -> str:
    """Mask a secret for safe logging — never print full keys."""
    if not secret:
        return "<missing>"
    if len(secret) <= 8:
        return "****"
    return f"{secret[:4]}…{secret[-4:]}"
