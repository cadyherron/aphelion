import pytest

from aphelion.agent_loop import run_agent
from aphelion.calculator import PERSONAS, inference_footprint, load_factors

from fakes import ScriptedClient, text, tool_call

GRID_US = load_factors()["electricity"]["grid_intensity"]["US_AVG"]


def test_footprint_for_1000_output_tokens():
    f = inference_footprint(1000)
    assert f["wh_low"] == pytest.approx(0.03)
    assert f["wh_high"] == pytest.approx(0.15)
    assert f["co2e_g_low"] == pytest.approx(0.03 * GRID_US)
    assert f["co2e_g_high"] == pytest.approx(0.15 * GRID_US)
    assert f["water_ml_low"] == pytest.approx(0.03 * 1.8)
    assert f["water_ml_high"] == pytest.approx(0.15 * 1.8)
    # Midpoints
    assert f["wh"] == pytest.approx(0.09)
    assert f["co2e_g"] == pytest.approx(0.09 * GRID_US)
    assert f["water_ml"] == pytest.approx(0.09 * 1.8)


def test_zero_tokens_is_zero():
    assert all(v == 0 for v in inference_footprint(0).values())


def test_agent_sums_output_tokens_across_tool_rounds():
    client = ScriptedClient([tool_call("get_estimate", "{}", output_tokens=400), text("done", output_tokens=250)])
    result = run_agent(client, PERSONAS["city_renter"]["profile"], [], [{"role": "user", "content": "hi"}])
    assert result.output_tokens == 650
