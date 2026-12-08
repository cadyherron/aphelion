"""Runtime configuration, read from environment variables (set by Cloud Run / Terraform)."""

import os
from dataclasses import dataclass, field
from typing import List


def _list(name: str, default: str = "") -> List[str]:
    return [v.strip() for v in os.environ.get(name, default).split(",") if v.strip()]


@dataclass(frozen=True)
class Settings:
    # Any OpenAI-compatible endpoint: a hosted open-weight provider, or our own vLLM on Cloud Run GPU.
    model_base_url: str = field(default_factory=lambda: os.environ.get("MODEL_BASE_URL", ""))
    model_api_key: str = field(default_factory=lambda: os.environ.get("MODEL_API_KEY", "not-needed"))
    model_name: str = field(default_factory=lambda: os.environ.get("MODEL_NAME", ""))
    # Reasoning models spend tokens "thinking" before answering, so this must leave room for both.
    model_max_tokens: int = field(default_factory=lambda: int(os.environ.get("MODEL_MAX_TOKENS", "4096")))
    model_timeout_s: float = field(default_factory=lambda: float(os.environ.get("MODEL_TIMEOUT_S", "60")))
    # Guardrails on the paid /chat endpoint (see ratelimit.py).
    chats_per_ip_per_minute: int = field(default_factory=lambda: int(os.environ.get("CHATS_PER_IP_PER_MINUTE", "10")))
    daily_chat_limit: int = field(default_factory=lambda: int(os.environ.get("DAILY_CHAT_LIMIT", "200")))
    allowed_origins: List[str] = field(default_factory=lambda: _list("ALLOWED_ORIGINS", "http://localhost:5173"))


def get_settings() -> Settings:
    return Settings()
