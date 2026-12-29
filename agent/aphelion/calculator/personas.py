"""Example people, defined as intake answers: the same buttons a real user clicks.

Personas go through exactly the same code path as users (profile_from_answers), so
they can never drift from the questionnaire, and the UI can pre-fill the questions
with a persona's answers so people can start from one and adjust.
"""

from __future__ import annotations

from typing import Dict

from .intake import profile_from_answers

_DEFINITIONS: Dict[str, Dict[str, object]] = {
    "suburban_commuter": {
        "label": "Suburban commuter",
        "blurb": "Family of 3 in a gas-heated house in Ohio, drives a gas car to work, a couple of short flights a year.",
        "answers": {
            "region": "OH",
            "household_size": "3",
            "home_size": "small_house",
            "heating_fuel": "natural_gas",
            "vehicle": "gas_car",
            "miles": "commute",
            "short_haul_flights": "2",
            "long_haul_flights": "0",
            "diet": "average",
        },
    },
    "city_renter": {
        "label": "City renter",
        "blurb": "Lives alone in an electric-heated apartment in New York, takes transit, flies 4 times a year.",
        "answers": {
            "region": "NY",
            "household_size": "1",
            "home_size": "apartment",
            "heating_fuel": "electric",
            "vehicle": "none",
            "short_haul_flights": "2",
            "long_haul_flights": "2",
            "diet": "vegetarian",
        },
    },
    "rural_homeowner": {
        "label": "Rural homeowner",
        "blurb": "Couple in an oil-heated house in Maine, drives a pickup truck, doesn't fly, eats a lot of meat.",
        "answers": {
            "region": "ME",
            "household_size": "2",
            "home_size": "large_house",
            "heating_fuel": "heating_oil",
            "vehicle": "gas_truck",
            "miles": "a_lot",
            "short_haul_flights": "0",
            "long_haul_flights": "0",
            "diet": "heavy_meat",
        },
    },
}


def _build() -> Dict[str, Dict[str, object]]:
    personas = {}
    for pid, d in _DEFINITIONS.items():
        result = profile_from_answers(d["answers"])  # type: ignore[arg-type]
        if result.assumptions:
            raise ValueError(f"persona {pid} must answer every question; missing {[a['field'] for a in result.assumptions]}")
        personas[pid] = {**d, "profile": result.profile}
    return personas


# {id: {label, blurb, answers, profile}}
PERSONAS = _build()
