"""Deterministic carbon footprint calculator.

All arithmetic for Aphelion lives here. The LLM never computes numbers; it calls
these functions through tools. Home energy (electricity, heating) is split across
the household; driving, flights and diet are per person.
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict

from .factors import DAYS_PER_YEAR, factors
from .model import COMBUSTION_FUELS, GASOLINE_VEHICLES, Estimate, Profile, Vehicle, round_kg

MONTHS_PER_YEAR = 12


def validate(p: Profile) -> None:
    errors = []
    if p.region not in factors().regions:
        errors.append(f"unknown region {p.region!r}")
    if p.household_size < 1:
        errors.append("household_size must be >= 1")
    for name in ("electricity_kwh_per_month", "heating_units_per_month", "miles_per_day",
                 "short_haul_flights", "long_haul_flights"):
        if getattr(p, name) < 0:
            errors.append(f"{name} must be >= 0")
    if errors:
        raise ValueError("; ".join(errors))


def profile_from_dict(data: Dict[str, Any]) -> Profile:
    """Build and validate a Profile from untrusted input (API, tool calls)."""
    unknown = set(data) - Profile.field_names()
    if unknown:
        raise ValueError(f"unknown profile fields: {sorted(unknown)}")
    p = Profile(**data)
    validate(p)
    return p


def estimate(p: Profile) -> Estimate:
    validate(p)
    f = factors()
    grid = f.grid(p.region)  # kg CO2e/kWh

    electricity = p.electricity_kwh_per_month * MONTHS_PER_YEAR * grid / p.household_size

    heating = 0.0
    if p.heating_fuel in COMBUSTION_FUELS:
        per_unit = f.heating_kg_co2e_per_unit(p.heating_fuel)
        heating = p.heating_units_per_month * MONTHS_PER_YEAR * per_unit / p.household_size

    annual_miles = p.miles_per_day * DAYS_PER_YEAR
    if p.vehicle in GASOLINE_VEHICLES:
        driving = annual_miles * f.gasoline_kg_co2e_per_mile(p.vehicle)
    elif p.vehicle == Vehicle.EV:
        driving = annual_miles * f.emission.ev_efficiency.value * grid
    else:
        driving = 0.0

    flights = (
        p.short_haul_flights * f.flight_kg_co2e_per_round_trip("short_haul")
        + p.long_haul_flights * f.flight_kg_co2e_per_round_trip("long_haul")
    )

    diet = f.diet_kg_co2e_per_year(p.diet)

    return Estimate(electricity=electricity, heating=heating, driving=driving, flights=flights, diet=diet)


def us_average_profile() -> Profile:
    """An average American, assembled from the same assumptions the intake uses."""
    a = factors().assumptions
    usage, avg = a.typical_usage, a.us_average
    return Profile(
        region="US_AVG",
        household_size=avg.household_size.value,
        electricity_kwh_per_month=usage.electricity_by_home["us_average"],
        heating_fuel="natural_gas",
        heating_units_per_month=usage.heating_by_home["us_average"],
        vehicle="gas_car",
        miles_per_day=avg.miles_per_day_per_person.value,
        short_haul_flights=avg.short_haul_flights.value,
        long_haul_flights=avg.long_haul_flights.value,
        diet="average",
    )


def us_average() -> Estimate:
    """An average American's footprint for the same categories, from the same calculator."""
    return estimate(us_average_profile())


def simulate_change(p: Profile, change: Dict[str, Any]) -> Dict[str, Any]:
    """Apply a partial profile override and report the difference.

    Example: simulate_change(profile, {"vehicle": "ev"})
    """
    unknown = set(change) - Profile.field_names()
    if unknown:
        raise ValueError(f"unknown profile fields: {sorted(unknown)}")
    before = estimate(p)
    after = estimate(replace(p, **change))
    delta = after.total - before.total
    return {
        "change": change,
        "before": before.to_dict(),
        "after": after.to_dict(),
        "delta_kg_per_year": round_kg(delta),
        "delta_pct": round(delta / before.total * 100) if before.total else 0,
    }
