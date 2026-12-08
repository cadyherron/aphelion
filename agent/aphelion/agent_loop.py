"""The coaching agent: a bounded tool-calling loop over a stateless conversation."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any, Dict, List

from .calculator import Profile, estimate, us_average
from .model_client import ModelClient
from .tools import run_tool, tool_specs

MAX_TOOL_ROUNDS = 4
EMPTY_REPLY = "Sorry, I lost my train of thought. Could you ask that again?"

# Sent (with tools withheld) when the model hits max_tokens mid-thought, to get an answer
# from what's already computed instead of failing.
WRAP_UP = (
    "You've run out of thinking time. Reply to the person now in at most 6 sentences, using only "
    "tool results already in this conversation. If part of the question can't be calculated with "
    "the tools, say so briefly and name a published source they could look at."
)

SYSTEM_PROMPT = """You are Aphelion, a friendly, practical climate coach.
You help one person find the changes that would cut their carbon footprint the most.

Rules:
- Never calculate or invent numbers about this person. Every figure about their footprint must come
  from a tool result. Use simulate_change to quantify any change before recommending it.
- General climate or energy questions (e.g. data centers, the grid, policy) are welcome. The tools
  can't answer them, so answer briefly from well-established sources, name the source (e.g. IEA, EPA),
  and say figures are approximate. Then, if it fits, connect it back to their own footprint.
- Prioritize by impact: start with the largest category and the biggest realistic reductions.
- Be concise: a few short sentences or a short list. Offer 1–3 options, not ten.
- Respect the person's situation; suggest realistic steps (e.g. fewer flights, not "never fly").
- If an estimate relies on assumptions, say so briefly and invite them to correct it.
- Stay on topic: personal carbon footprint, energy, transport, food and related policy.

When the tools can't fully answer (they only cover yearly operating emissions: no manufacturing or
"embodied" emissions, no costs, no specific product models):
- Say in one sentence what the tools don't cover.
- You may give published figures as context (name the source, say they're approximate), but don't
  combine them with tool results into new numbers about this person.
- Offer what you CAN calculate, and answer. Decide quickly; don't deliberate over wording.

If the person mentions something that differs from their profile (e.g. they say they own a car but
the profile has none), say which assumption you used, or ask for the missing detail in one question.

The person's current profile (annual, per person):
{context}
"""


@dataclass
class ChatResult:
    reply: str
    tool_calls: List[Dict[str, Any]] = field(default_factory=list)
    # Summed across every model call in this turn (tool rounds included).
    input_tokens: int = 0
    output_tokens: int = 0


def _context(profile: Profile, assumptions: List[Dict[str, str]]) -> str:
    ctx: Dict[str, Any] = {
        "profile": profile.to_dict(),
        "estimate_kg_co2e": estimate(profile).to_dict(),
        "average_american_same_categories_kg_co2e": us_average().to_dict(),
    }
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
    tokens_in = tokens_out = 0

    for round_ in range(MAX_TOOL_ROUNDS + 1):
        # On the final round, withhold tools so the model must answer in text.
        offer_tools = tools if round_ < MAX_TOOL_ROUNDS else None
        msg = client.complete(messages, offer_tools)
        tokens_in += msg.input_tokens
        tokens_out += msg.output_tokens
        if msg.truncated:
            # Out of tokens mid-thought (any partial tool calls are unusable). One bounded retry,
            # tools off, asking for an answer from what's already computed.
            msg = client.complete([*messages, {"role": "system", "content": WRAP_UP}], None)
            tokens_in += msg.input_tokens
            tokens_out += msg.output_tokens
            msg.tool_calls = []
        if not msg.tool_calls:
            reply = (msg.content or "").strip()
            if not reply:  # models occasionally return an empty turn; never send that to the client
                reply = EMPTY_REPLY
            return ChatResult(reply=reply, tool_calls=trace, input_tokens=tokens_in, output_tokens=tokens_out)

        messages.append(msg.to_message())
        for call in msg.tool_calls:
            result = run_tool(call.name, call.arguments, profile)
            trace.append({"name": call.name, "arguments": call.arguments, "result": result})
            messages.append({"role": "tool", "tool_call_id": call.id, "content": json.dumps(result)})

    return ChatResult(
        reply="Sorry, I couldn't finish that. Could you rephrase?",
        tool_calls=trace,
        input_tokens=tokens_in,
        output_tokens=tokens_out,
    )
