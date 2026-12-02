"""The coaching agent: a bounded tool-calling loop over a stateless conversation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List

from .calculator import Profile, estimate
from .model_client import ModelClient
from .tools import run_tool, tool_specs

MAX_TOOL_ROUNDS = 4

SYSTEM_PROMPT = """You are Aphelion, a friendly, practical climate coach.
You help one person find the changes that would cut their carbon footprint the most.

Rules:
- Never calculate or invent numbers. Every figure you state must come from a tool result.
  Use simulate_change to quantify any change before recommending it.
- Prioritize by impact: start with the largest category and the biggest realistic reductions.
- Be concise: a few short sentences or a short list. Offer 1–3 options, not ten.
- Respect the person's situation; suggest realistic steps (e.g. fewer flights, not "never fly").
- If an estimate relies on assumptions, say so briefly and invite them to correct it.
- Stay on topic: personal carbon footprint, energy, transport, food and related policy.

The person's current profile (annual, per person):
{context}
"""


@dataclass
class ChatResult:
    reply: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)


def _context(profile: Profile, assumptions: List[Dict[str, str]]) -> str:
    ctx: Dict[str, Any] = {"profile": profile.to_dict(), "estimate_kg_co2e": estimate(profile).to_dict()}
    if assumptions:
        ctx["assumed_because_user_was_not_sure"] = [a["assumed"] for a in assumptions]
    return json.dumps(ctx, indent=2)


def run_agent(
    client: ModelClient,
    profile: Profile,
    assumptions: List[Dict[str, str]],
    history: List[Dict[str, str]],
) -> ChatResult:
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": SYSTEM_PROMPT.format(context=_context(profile, assumptions))},
        *history,
    ]
    tools = tool_specs()
    trace: List[Dict[str, Any]] = []

    for round_ in range(MAX_TOOL_ROUNDS + 1):
        # On the final round, withhold tools so the model must answer in text.
        offer_tools = tools if round_ < MAX_TOOL_ROUNDS else None
        msg = client.complete(messages, offer_tools)
        if not msg.tool_calls:
            return ChatResult(reply=(msg.content or "").strip(), tool_calls=trace)

        messages.append(msg.to_message())
        for call in msg.tool_calls:
            result = run_tool(call.name, call.arguments, profile)
            trace.append({"name": call.name, "arguments": call.arguments, "result": result})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})

    return ChatResult(reply="Sorry, I couldn't finish that. Could you rephrase?", tool_calls=trace)
