"""Deterministic carbon footprint calculator.

All arithmetic for Aphelion lives here. The LLM never computes numbers; it calls
these functions through tools. Home energy (electricity, heating) is split across
the household; driving, flights and diet are per person.
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, fields, replace
from functools import lru_cache
from pathlib import Path
from typing import Any, Dict, Optional

FACTORS_PATH = Path(__file__).with_name("factors.json")

DAYS_PER_YEAR = 365
MONTHS_PER_YEAR = 12


@lru_cache(maxsize=1)
def load_factors() -> Dict[str, Any]:
    with FACTORS_PATH.open() as f:
        return json.load(f)


@dataclass(frozen=True)
class Profile:
    """Answers to the 5 intake questions (or a persona's preset answers)."""

    # Q1: home electricity
    region: str = "US_AVG"
    household_size: int = 1
    electricity_kwh_per_month: Optional[float] = None
    electricity_bill_usd_per_month: Optional[float] = None
    # Q2: heating
    heating_fuel: str = "none"
    heating_units_per_month: float = 0.0  # therms (gas) or gallons (oil, propane)
    # Q3: driving
    vehicle: str = "none"
    miles_per_day: float = 0.0
    # Q4: flights (round trips per year)
    short_haul_flights: int = 0
    long_haul_flights: int = 0
    # Q5: diet
    diet: str = "average"

    def validate(self) -> None:
        f = load_factors()
        errors = []
        if self.region not in f["electricity"]["grid_intensity"]:
            errors.append(f"unknown region {self.region!r}")
        if self.household_size < 1:
            errors.append("household_size must be >= 1")
        if self.heating_fuel not in f["heating"]["fuels"]:
            errors.append(f"unknown heating_fuel {self.heating_fuel!r}")
        if self.vehicle not in f["vehicles"]["types"]:
            errors.append(f"unknown vehicle {self.vehicle!r}")
        if self.diet not in f["diet"]["types"]:
            errors.append(f"unknown diet {self.diet!r}")
        for name in (
            "electricity_kwh_per_month",
            "electricity_bill_usd_per_month",
            "heating_units_per_month",
            "miles_per_day",
            "short_haul_flights",
            "long_haul_flights",
        ):
            value = getattr(self, name)
            if value is not None and value < 0:
                errors.append(f"{name} must be >= 0")
        if errors:
            raise ValueError("; ".join(errors))

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "Profile":
        known = {fld.name for fld in fields(cls)}
        unknown = set(data) - known
        if unknown:
            raise ValueError(f"unknown profile fields: {sorted(unknown)}")
        profile = cls(**data)
        profile.validate()
        return profile


@dataclass(frozen=True)
class Estimate:
    """Annual kg CO2e per person, by category."""

    electricity: float
    heating: float
    driving: float
    flights: float
    diet: float

    @property
    def total(self) -> float:
        return self.electricity + self.heating + self.driving + self.flights + self.diet

    def to_dict(self) -> Dict[str, float]:
        d = {k: round(v, 1) for k, v in asdict(self).items()}
        d["total"] = round(self.total, 1)
        return d


def _monthly_kwh(p: Profile, f: Dict[str, Any]) -> float:
    if p.electricity_kwh_per_month is not None:
        return p.electricity_kwh_per_month
    if p.electricity_bill_usd_per_month is not None:
        return p.electricity_bill_usd_per_month / f["electricity"]["avg_price_usd_per_kwh"]["value"]
    return 0.0


def estimate(p: Profile) -> Estimate:
    p.validate()
    f = load_factors()
    grid = f["electricity"]["grid_intensity"][p.region]

    electricity = _monthly_kwh(p, f) * MONTHS_PER_YEAR * grid / p.household_size

    fuel = f["heating"]["fuels"][p.heating_fuel]
    heating = p.heating_units_per_month * MONTHS_PER_YEAR * fuel["kg_co2e_per_unit"] / p.household_size

    v = f["vehicles"]["types"][p.vehicle]
    annual_miles = p.miles_per_day * DAYS_PER_YEAR
    if "mpg" in v:
        driving = annual_miles / v["mpg"] * f["vehicles"]["kg_co2_per_gallon_gasoline"]
    elif "kwh_per_mile" in v:
        driving = annual_miles * v["kwh_per_mile"] * grid
    else:
        driving = 0.0

    flights = (
        p.short_haul_flights * f["flights"]["short_haul_round_trip"]
        + p.long_haul_flights * f["flights"]["long_haul_round_trip"]
    )

    diet = float(f["diet"]["types"][p.diet])

    return Estimate(electricity=electricity, heating=heating, driving=driving, flights=flights, diet=diet)


def us_average() -> Estimate:
    """An average American's footprint for the same categories, from the same calculator."""
    return estimate(Profile(**load_factors()["us_average_benchmark"]["profile"]))


def simulate_change(p: Profile, change: Dict[str, Any]) -> Dict[str, Any]:
    """Apply a partial profile override and report the difference.

    Example: simulate_change(profile, {"vehicle": "ev"})
    """
    known = {fld.name for fld in fields(Profile)}
    unknown = set(change) - known
    if unknown:
        raise ValueError(f"unknown profile fields: {sorted(unknown)}")
    before = estimate(p)
    after_profile = replace(p, **change)
    after = estimate(after_profile)
    return {
        "change": change,
        "before": before.to_dict(),
        "after": after.to_dict(),
        "delta_kg_per_year": round(after.total - before.total, 1),
        "delta_pct": round((after.total - before.total) / before.total * 100, 1) if before.total else 0.0,
    }
