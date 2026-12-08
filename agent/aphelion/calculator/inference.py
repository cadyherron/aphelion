"""Footprint of the coach's own model calls: energy, CO2e and water, as low–high ranges."""

from __future__ import annotations

from typing import Dict

from .estimate import load_factors


def inference_footprint(output_tokens: int) -> Dict[str, float]:
    f = load_factors()
    inf = f["inference"]
    wh_low = output_tokens * inf["wh_per_output_token"]["low"]
    wh_high = output_tokens * inf["wh_per_output_token"]["high"]
    g_per_wh = f["electricity"]["grid_intensity"][inf["grid"]["region"]]  # kg/kWh == g/Wh
    ml_per_wh = inf["water_l_per_kwh"]["value"]  # L/kWh == mL/Wh
    wh = (wh_low + wh_high) / 2  # midpoint, shown in the UI; the range is kept for transparency
    return {
        "output_tokens": output_tokens,
        "wh": wh,
        "co2e_g": wh * g_per_wh,
        "water_ml": wh * ml_per_wh,
        "wh_low": wh_low,
        "wh_high": wh_high,
        "co2e_g_low": wh_low * g_per_wh,
        "co2e_g_high": wh_high * g_per_wh,
        "water_ml_low": wh_low * ml_per_wh,
        "water_ml_high": wh_high * ml_per_wh,
    }
