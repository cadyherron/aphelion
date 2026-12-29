"""Core types: the user's Profile, the resulting Estimate, and the closed sets of choices."""

from __future__ import annotations

from dataclasses import asdict, dataclass, fields
from enum import Enum
from typing import Any, Dict


class HeatingFuel(str, Enum):
    NATURAL_GAS = "natural_gas"
    HEATING_OIL = "heating_oil"
    PROPANE = "propane"
    ELECTRIC = "electric"  # counted in electricity use
    NONE = "none"


class Vehicle(str, Enum):
    GAS_CAR = "gas_car"
    GAS_TRUCK = "gas_truck"
    HYBRID = "hybrid"
    EV = "ev"
    NONE = "none"


class Diet(str, Enum):
    HEAVY_MEAT = "heavy_meat"
    AVERAGE = "average"
    VEGETARIAN = "vegetarian"
    VEGAN = "vegan"


# Fuels burned at home (have their own emission factor); electric/none don't.
COMBUSTION_FUELS = (HeatingFuel.NATURAL_GAS, HeatingFuel.HEATING_OIL, HeatingFuel.PROPANE)
GASOLINE_VEHICLES = (Vehicle.GAS_CAR, Vehicle.GAS_TRUCK, Vehicle.HYBRID)

_ENUM_FIELDS = {"heating_fuel": HeatingFuel, "vehicle": Vehicle, "diet": Diet}


@dataclass(frozen=True)
class Profile:
    """Calculator inputs, produced from intake answers (users and personas alike)."""

    region: str = "US_AVG"  # state code with a grid factor, or US_AVG
    household_size: float = 1  # home energy is split across the household
    electricity_kwh_per_month: float = 0.0
    heating_fuel: HeatingFuel = HeatingFuel.NONE
    heating_units_per_month: float = 0.0  # therms (natural gas) or gallons (oil, propane)
    vehicle: Vehicle = Vehicle.NONE
    miles_per_day: float = 0.0
    short_haul_flights: float = 0  # round trips per year
    long_haul_flights: float = 0
    diet: Diet = Diet.AVERAGE

    def __post_init__(self) -> None:
        # Accept plain strings (from JSON, the model's tool calls) and coerce to enums.
        for name, enum in _ENUM_FIELDS.items():
            raw = getattr(self, name)
            try:
                object.__setattr__(self, name, enum(raw))
            except ValueError:
                raise ValueError(f"unknown {name} {raw!r}; expected one of {[e.value for e in enum]}") from None

    def to_dict(self) -> Dict[str, Any]:
        return {k: (v.value if isinstance(v, Enum) else v) for k, v in asdict(self).items()}

    @classmethod
    def field_names(cls) -> set:
        return {f.name for f in fields(cls)}


@dataclass(frozen=True)
class Estimate:
    """Annual kg CO2e per person, by category. Full precision; round only for display."""

    electricity: float
    heating: float
    driving: float
    flights: float
    diet: float

    @property
    def total(self) -> float:
        return self.electricity + self.heating + self.driving + self.flights + self.diet

    def to_dict(self) -> Dict[str, int]:
        """Display values: nearest 10 kg. Inputs are approximate, so more digits would be false precision.
        The total is rounded from the unrounded sum, so categories may not add up exactly (±10 kg)."""
        d = {k: round_kg(v) for k, v in asdict(self).items()}
        d["total"] = round_kg(self.total)
        return d


def round_kg(kg: float) -> int:
    """Round a kg CO2e quantity for display: nearest 10 kg."""
    return int(round(kg, -1))
