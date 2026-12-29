"""Tools the coach can call. All numbers the coach states must come from here."""

from __future__ import annotations

import json
from typing import Any, Dict, List

from .calculator import Diet, HeatingFuel, Profile, Vehicle, estimate, factors, simulate_change


def _change_properties() -> Dict[str, Any]:
    # Allowed values come from the same enums and data the calculator validates against.
    return {
        "region": {"type": "string", "enum": list(factors().regions)},
        "household_size": {"type": "number", "minimum": 1},
        "electricity_kwh_per_month": {"type": "number", "minimum": 0},
        "heating_fuel": {"type": "string", "enum": [e.value for e in HeatingFuel]},
        "heating_units_per_month": {
            "type": "number",
            "minimum": 0,
            "description": "therms for natural_gas; gallons for heating_oil or propane",
        },
        "vehicle": {"type": "string", "enum": [e.value for e in Vehicle]},
        "miles_per_day": {"type": "number", "minimum": 0},
        "short_haul_flights": {"type": "integer", "minimum": 0, "description": "round trips per year"},
        "long_haul_flights": {"type": "integer", "minimum": 0, "description": "round trips per year"},
        "diet": {"type": "string", "enum": [e.value for e in Diet]},
    }


def tool_specs() -> List[Dict[str, Any]]:
    return [
        {
            "type": "function",
            "function": {
                "name": "get_estimate",
                "description": "Get the user's current annual footprint (kg CO2e per person) broken down by category.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "simulate_change",
                "description": (
                    "Estimate the effect of changing one or more parts of the user's profile. "
                    "Pass only the fields that change, with their NEW values. Returns before/after "
                    "breakdowns and the annual difference in kg CO2e. Call this for every reduction you mention."
                ),
                "parameters": {
                    "type": "object",
                    "properties": _change_properties(),
                    "minProperties": 1,
                },
            },
        },
    ]


def run_tool(name: str, raw_args: str, profile: Profile) -> Dict[str, Any]:
    """Execute a tool call. Errors are returned to the model (so it can retry), never raised."""
    try:
        args = json.loads(raw_args) if raw_args else {}
        if not isinstance(args, dict):
            raise ValueError("arguments must be a JSON object")
        if name == "get_estimate":
            return estimate(profile).to_dict()
        if name == "simulate_change":
            # Some models wrap arguments as {"change": {...}}; accept both.
            change = args.get("change", args) if set(args) == {"change"} else args
            if not change:
                raise ValueError("provide at least one field to change")
            return simulate_change(profile, change)
        return {"error": f"unknown tool {name!r}"}
    except (ValueError, TypeError) as e:
        return {"error": str(e)}
