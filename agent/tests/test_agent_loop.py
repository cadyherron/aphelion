import json

from aphelion.agent_loop import MAX_TOOL_ROUNDS, run_agent
from aphelion.calculator import PERSONAS
from aphelion.tools import run_tool, tool_specs

from fakes import ScriptedClient, text, tool_call

PROFILE = PERSONAS["suburban_commuter"]["profile"]
ASK = [{"role": "user", "content": "What's my biggest lever?"}]


def test_plain_answer_without_tools():
    client = ScriptedClient([text("Driving is your biggest category.")])
    result = run_agent(client, PROFILE, [], ASK)
    assert result.reply == "Driving is your biggest category."
    assert result.tool_calls == []


def test_empty_model_reply_is_replaced():
    from aphelion.agent_loop import EMPTY_REPLY

    for empty in ("", "   ", None):
        result = run_agent(ScriptedClient([text(empty)]), PROFILE, [], ASK)
        assert result.reply == EMPTY_REPLY


def test_truncated_turn_gets_one_wrap_up_call_without_tools():
    from aphelion.agent_loop import WRAP_UP
    from aphelion.model_client import AssistantMessage

    cut_off = AssistantMessage(content=None, output_tokens=4096, truncated=True)
    client = ScriptedClient(
        [tool_call("simulate_change", '{"vehicle": "ev"}', output_tokens=500), cut_off, text("Short answer.", output_tokens=200)]
    )
    result = run_agent(client, PROFILE, [], ASK)
    assert result.reply == "Short answer."
    assert result.output_tokens == 500 + 4096 + 200
    wrap = client.calls[-1]
    assert wrap["tools"] is None
    assert wrap["messages"][-1] == {"role": "system", "content": WRAP_UP}
    # The tool result from the earlier round is still in context for the wrap-up.
    assert any(m.get("role") == "tool" for m in wrap["messages"])


def test_truncated_wrap_up_that_is_also_empty_falls_back():
    from aphelion.agent_loop import EMPTY_REPLY
    from aphelion.model_client import AssistantMessage

    cut_off = AssistantMessage(content=None, truncated=True)
    client = ScriptedClient([cut_off, AssistantMessage(content="", truncated=True)])
    assert run_agent(client, PROFILE, [], ASK).reply == EMPTY_REPLY
    assert len(client.calls) == 2  # bounded: no retry loop


def test_tool_call_result_is_fed_back_to_model():
    client = ScriptedClient([tool_call("simulate_change", '{"vehicle": "ev"}'), text("Switching to an EV saves a lot.")])
    result = run_agent(client, PROFILE, [], ASK)
    assert result.reply.startswith("Switching")
    assert result.tool_calls[0]["result"]["delta_kg_per_year"] < 0
    tool_msg = client.calls[1]["messages"][-1]
    assert tool_msg["role"] == "tool" and tool_msg["tool_call_id"] == "call_1"
    assert json.loads(tool_msg["content"])["delta_kg_per_year"] < 0


def test_system_prompt_includes_estimate_and_assumptions():
    client = ScriptedClient([text("ok")])
    run_agent(client, PROFILE, [{"field": "diet", "assumed": "a diet with some meat"}], ASK)
    system = client.calls[0]["messages"][0]["content"]
    assert "estimate_kg_co2e" in system and "a diet with some meat" in system


def test_loop_is_bounded_and_last_round_withholds_tools():
    looping = [tool_call("get_estimate", "{}", id=f"c{i}") for i in range(MAX_TOOL_ROUNDS)]
    client = ScriptedClient(looping + [text("Here's a summary.")])
    result = run_agent(client, PROFILE, [], ASK)
    assert result.reply == "Here's a summary."
    assert len(client.calls) == MAX_TOOL_ROUNDS + 1
    assert client.calls[-1]["tools"] is None


def test_bad_tool_arguments_return_error_to_model():
    assert "error" in run_tool("simulate_change", "not json", PROFILE)
    assert "error" in run_tool("simulate_change", '{"diet": "carnivore"}', PROFILE)
    assert "error" in run_tool("simulate_change", "{}", PROFILE)
    assert "error" in run_tool("nope", "{}", PROFILE)


def test_wrapped_change_arguments_are_accepted():
    assert run_tool("simulate_change", '{"change": {"diet": "vegan"}}', PROFILE)["delta_kg_per_year"] < 0


def test_tool_schema_enums_match_factors():
    props = tool_specs()[1]["function"]["parameters"]["properties"]
    assert "ev" in props["vehicle"]["enum"]
    assert "miles_per_day" in props
