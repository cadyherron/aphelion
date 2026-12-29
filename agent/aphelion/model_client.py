"""Model access behind a small interface.

The agent loop only depends on `ModelClient`. The OpenAI-compatible implementation
covers both a hosted open-weight provider and self-hosted vLLM, so moving between
them is a config change (MODEL_PROFILE, see model_profiles.json), not a code change.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from .config import Settings
from .model_profiles import ModelProfile, get_profile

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
    def __init__(self, settings: Settings, profile: Optional[ModelProfile] = None):
        try:
            self.profile = profile or get_profile(settings.model_profile)
        except KeyError as e:
            raise ModelError(str(e.args[0])) from e
        api_key = self.profile.api_key()
        if not api_key:
            key_var = f"{self.profile.provider.upper()}_API_KEY"
            raise ModelError(f"no API key for {self.profile.provider}: set {key_var} or MODEL_API_KEY")
        from openai import OpenAI  # imported lazily so tests don't need network config

        self._client = OpenAI(
            base_url=self.profile.base_url,
            api_key=api_key,
            timeout=settings.model_timeout_s,
            max_retries=1,
        )
        self._model = self.profile.model
        self._max_tokens = self.profile.max_tokens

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
            # Usually a reasoning model that spent the whole budget thinking. Raise the profile's max_tokens.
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
