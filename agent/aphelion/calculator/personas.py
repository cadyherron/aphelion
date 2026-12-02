"""Preset intake answers. Personas produce the same Profile as the questionnaire."""

from __future__ import annotations

from typing import Dict

from .estimate import Profile

PERSONAS: Dict[str, Dict[str, object]] = {
    "suburban_commuter": {
        "label": "Suburban commuter",
        "blurb": "Family of 3 in a gas-heated house, drives a gas car to work, a couple of short flights a year.",
        "profile": Profile(
            region="US_AVG",
            household_size=3,
            electricity_kwh_per_month=1000,
            heating_fuel="natural_gas",
            heating_units_per_month=60,
            vehicle="gas_car",
            miles_per_day=35,
            short_haul_flights=2,
            diet="average",
        ),
    },
    "city_renter": {
        "label": "City renter",
        "blurb": "Lives alone in an electric-heated apartment in New York, takes transit, flies 4 times a year.",
        "profile": Profile(
            region="NY",
            household_size=1,
            electricity_kwh_per_month=400,
            heating_fuel="electric",
            vehicle="none",
            short_haul_flights=2,
            long_haul_flights=2,
            diet="vegetarian",
        ),
    },
    "rural_homeowner": {
        "label": "Rural homeowner",
        "blurb": "Couple in an oil-heated house, drives a pickup truck, doesn't fly, eats a lot of meat.",
        "profile": Profile(
            region="US_AVG",
            household_size=2,
            electricity_kwh_per_month=900,
            heating_fuel="heating_oil",
            heating_units_per_month=60,
            vehicle="gas_truck",
            miles_per_day=45,
            diet="heavy_meat",
        ),
    },
}
