from typing import Any, Dict, List, Optional

from aphelion.model_client import AssistantMessage, ToolCall


class ScriptedClient:
    """Returns pre-scripted assistant messages and records what it was sent."""

    def __init__(self, script: List[AssistantMessage]):
        self.script = list(script)
        self.calls: List[Dict[str, Any]] = []

    def complete(self, messages, tools: Optional[list] = None) -> AssistantMessage:
        self.calls.append({"messages": [dict(m) for m in messages], "tools": tools})
        return self.script.pop(0)


def tool_call(name: str, arguments: str, id: str = "call_1") -> AssistantMessage:
    return AssistantMessage(content=None, tool_calls=[ToolCall(id=id, name=name, arguments=arguments)])


def text(content: str) -> AssistantMessage:
    return AssistantMessage(content=content)
