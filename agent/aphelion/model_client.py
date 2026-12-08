"""Model access behind a small interface.

The agent loop only depends on `ModelClient`. The OpenAI-compatible implementation
covers both a hosted open-weight provider and self-hosted vLLM, so moving between
them is a config change (MODEL_BASE_URL / MODEL_NAME), not a code change.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from .config import Settings

log = logging.getLogger("aphelion.model")


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON string as produced by the model


@dataclass
class AssistantMessage:
    content: Optional[str]
    tool_calls: List[ToolCall] = field(default_factory=list)
    # Token usage reported by the provider. Output includes hidden reasoning tokens.
    input_tokens: int = 0
    output_tokens: int = 0
    # True when the provider stopped at max_tokens (usually: a reasoning model spent it all thinking).
    truncated: bool = False

    def to_message(self) -> Dict[str, Any]:
        msg: Dict[str, Any] = {"role": "assistant", "content": self.content or ""}
        if self.tool_calls:
            msg["tool_calls"] = [
                {"id": c.id, "type": "function", "function": {"name": c.name, "arguments": c.arguments}}
                for c in self.tool_calls
            ]
        return msg


class ModelError(RuntimeError):
    pass


class ModelUnavailable(ModelError):
    """The provider refused for account reasons: out of credits (402) or rate limited (429)."""


class ModelClient(Protocol):
    def complete(
        self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]] = None
    ) -> AssistantMessage: ...


class OpenAICompatibleClient:
    def __init__(self, settings: Settings):
        if not settings.model_base_url or not settings.model_name:
            raise ModelError("MODEL_BASE_URL and MODEL_NAME must be set")
        from openai import OpenAI  # imported lazily so tests don't need network config

        self._client = OpenAI(
            base_url=settings.model_base_url,
            api_key=settings.model_api_key,
            timeout=settings.model_timeout_s,
            max_retries=1,
        )
        self._model = settings.model_name
        self._max_tokens = settings.model_max_tokens

    def complete(
        self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]] = None
    ) -> AssistantMessage:
        kwargs: Dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": self._max_tokens,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        try:
            resp = self._client.chat.completions.create(**kwargs)
        except Exception as e:  # network, timeout, 4xx/5xx
            status = getattr(e, "status_code", None)
            if status in (402, 429):
                log.error("model provider refused request: HTTP %s (402 = out of credits)", status)
                raise ModelUnavailable(f"provider returned {status}") from e
            raise ModelError(f"model call failed: {type(e).__name__}") from e
        choice = resp.choices[0]
        msg = choice.message
        if choice.finish_reason == "length":
            # Usually a reasoning model that spent the whole budget thinking. Raise MODEL_MAX_TOKENS.
            log.warning(
                "model hit max_tokens=%d (completion_tokens=%s); reply may be empty or truncated",
                self._max_tokens,
                getattr(resp.usage, "completion_tokens", "?"),
            )
        calls = [
            ToolCall(id=c.id, name=c.function.name, arguments=c.function.arguments or "{}")
            for c in (msg.tool_calls or [])
        ]
        usage = resp.usage
        return AssistantMessage(
            content=msg.content,
            tool_calls=calls,
            input_tokens=getattr(usage, "prompt_tokens", 0) or 0,
            output_tokens=getattr(usage, "completion_tokens", 0) or 0,
            truncated=choice.finish_reason == "length",
        )
