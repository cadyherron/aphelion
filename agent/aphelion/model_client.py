"""Model access behind a small interface.

The agent loop only depends on `ModelClient`. The OpenAI-compatible implementation
covers both a hosted open-weight provider and self-hosted vLLM, so moving between
them is a config change (MODEL_BASE_URL / MODEL_NAME), not a code change.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol

from .config import Settings


@dataclass
class ToolCall:
    id: str
    name: str
    arguments: str  # raw JSON string as produced by the model


@dataclass
class AssistantMessage:
    content: Optional[str]
    tool_calls: List[ToolCall] = field(default_factory=list)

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

    def complete(
        self, messages: List[Dict[str, Any]], tools: Optional[List[Dict[str, Any]]] = None
    ) -> AssistantMessage:
        kwargs: Dict[str, Any] = {
            "model": self._model,
            "messages": messages,
            "temperature": 0.2,
            "max_tokens": 700,
        }
        if tools:
            kwargs["tools"] = tools
            kwargs["tool_choice"] = "auto"
        try:
            resp = self._client.chat.completions.create(**kwargs)
        except Exception as e:  # network, timeout, 5xx, bad request
            raise ModelError(f"model call failed: {type(e).__name__}") from e
        msg = resp.choices[0].message
        calls = [
            ToolCall(id=c.id, name=c.function.name, arguments=c.function.arguments or "{}")
            for c in (msg.tool_calls or [])
        ]
        return AssistantMessage(content=msg.content, tool_calls=calls)
