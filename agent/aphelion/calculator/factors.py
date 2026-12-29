"""Typed, validated access to the calculator's data files.

data/
  emission_factors.json  published science: grid, fuels, vehicles, flights, diet
  assumptions.json       product decisions: what "Small house" or "Not sure" means, US-average inputs
  inference.json         footprint of the coach's own model calls
  sources.json           bibliography; every factor cites one of these by id

Every number has the same shape: value + unit + confidence (+ source, + note).
Everything is loaded and checked once, at import: a missing factor, a wrong unit or an
unknown source fails at startup instead of inside a request.
"""

from functools import lru_cache
from pathlib import Path
from typing import Dict, Literal, Optional

from pydantic import BaseModel, ConfigDict, model_validator

from .model import COMBUSTION_FUELS, GASOLINE_VEHICLES, Diet, HeatingFuel, Vehicle

DATA_DIR = Path(__file__).with_name("data")

Confidence = Literal["published", "derived", "estimate"]


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Source(_Strict):
    title: str
    publisher: str
    year: int
    url: str


class Factor(_Strict):
    """One number with its provenance."""

    value: float
    unit: str
    confidence: Confidence
    source: Optional[str] = None
    note: Optional[str] = None

    @model_validator(mode="after")
    def _sourced(self) -> "Factor":
        if self.confidence != "estimate" and not self.source:
            raise ValueError(f"{self.confidence} factor needs a source")
        return self


class FactorTable(_Strict):
    """Several numbers sharing unit and provenance (e.g. one per state)."""

    unit: str
    confidence: Confidence
    source: Optional[str] = None
    note: Optional[str] = None
    values: Dict[str, float]

    @model_validator(mode="after")
    def _sourced(self) -> "FactorTable":
        if self.confidence != "estimate" and not self.source:
            raise ValueError(f"{self.confidence} table needs a source")
        return self

    def __getitem__(self, key: str) -> float:
        return self.values[key]


def _expect_unit(name: str, item, unit: str) -> None:
    if item.unit != unit:
        raise ValueError(f"{name}: expected unit {unit!r}, got {item.unit!r}")


class EmissionFactors(_Strict):
    grid_intensity: FactorTable
    heating_fuels: Dict[HeatingFuel, Factor]
    gasoline: Factor
    fuel_economy: FactorTable
    ev_efficiency: Factor
    flights: FactorTable
    diet: FactorTable

    @model_validator(mode="after")
    def _check(self) -> "EmissionFactors":
        _expect_unit("grid_intensity", self.grid_intensity, "kg CO2e/kWh")
        _expect_unit("gasoline", self.gasoline, "kg CO2/gallon")
        _expect_unit("fuel_economy", self.fuel_economy, "mi/gallon")
        _expect_unit("ev_efficiency", self.ev_efficiency, "kWh/mi")
        _expect_unit("flights", self.flights, "kg CO2e/round trip")
        _expect_unit("diet", self.diet, "kg CO2e/person/year")
        if "US_AVG" not in self.grid_intensity.values:
            raise ValueError("grid_intensity needs a US_AVG row")
        if set(self.heating_fuels) != set(COMBUSTION_FUELS):
            raise ValueError(f"heating_fuels must cover exactly {[f.value for f in COMBUSTION_FUELS]}")
        if set(self.fuel_economy.values) != {v.value for v in GASOLINE_VEHICLES}:
            raise ValueError("fuel_economy must cover every gasoline vehicle")
        if set(self.flights.values) != {"short_haul", "long_haul"}:
            raise ValueError("flights must define short_haul and long_haul")
        if set(self.diet.values) != {d.value for d in Diet}:
            raise ValueError("diet must cover every Diet")
        return self


class TypicalUsage(_Strict):
    electricity_by_home: FactorTable
    heating_by_home: FactorTable
    fuel_units_per_therm: FactorTable
    miles_per_day_per_driver: FactorTable


class UsAverage(_Strict):
    household_size: Factor
    miles_per_day_per_person: Factor
    short_haul_flights: Factor
    long_haul_flights: Factor


class Assumptions(_Strict):
    typical_usage: TypicalUsage
    us_average: UsAverage
    not_sure_defaults: Dict[str, str]


class Inference(_Strict):
    wh_per_output_token: FactorTable
    grid_region: str
    water_per_kwh: Factor


class Factors(_Strict):
    emission: EmissionFactors
    assumptions: Assumptions
    inference: Inference
    sources: Dict[str, Source]

    @model_validator(mode="after")
    def _cross_check(self) -> "Factors":
        cited = []

        def walk(obj) -> None:
            if isinstance(obj, (Factor, FactorTable)):
                if obj.source:
                    cited.append(obj.source)
            elif isinstance(obj, BaseModel):
                for name in type(obj).model_fields:
                    walk(getattr(obj, name))
            elif isinstance(obj, dict):
                for v in obj.values():
                    walk(v)

        walk(self.emission)
        walk(self.assumptions)
        walk(self.inference)
        unknown = sorted(set(cited) - set(self.sources))
        if unknown:
            raise ValueError(f"unknown source ids: {unknown}")
        if self.inference.grid_region not in self.emission.grid_intensity.values:
            raise ValueError("inference.grid_region must be a grid_intensity key")
        return self

    # ---- convenience ----

    @property
    def regions(self) -> Dict[str, float]:
        return self.emission.grid_intensity.values

    def grid(self, region: str) -> float:
        return self.emission.grid_intensity[region]


def _read(name: str) -> str:
    return (DATA_DIR / name).read_text()


@lru_cache(maxsize=1)
def factors() -> Factors:
    import json

    return Factors(
        emission=EmissionFactors.model_validate_json(_read("emission_factors.json")),
        assumptions=Assumptions.model_validate_json(_read("assumptions.json")),
        inference=Inference.model_validate_json(_read("inference.json")),
        sources={k: Source(**v) for k, v in json.loads(_read("sources.json")).items()},
    )


# Fail fast at import if the data is invalid.
factors()
