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

from .model import COMBUSTION_FUELS, GASOLINE_VEHICLES, Diet, HeatingFuel, Vehicle  # noqa: F401

DATA_DIR = Path(__file__).with_name("data")

# Unit conversions (exact by definition).
KG_PER_LB = 0.45359237
KWH_PER_MWH = 1000
MMBTU_PER_THERM = 0.1
DAYS_PER_YEAR = 365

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


class GhgFactor(_Strict):
    """Per-gas emissions for one unit of activity, as EPA publishes them (CO2 in kg, CH4/N2O in g)."""

    per: str  # unit of activity: "gallon", "mmBtu", "passenger-mile", "vehicle-mile"
    kg_co2: float = 0.0
    g_ch4: float = 0.0
    g_n2o: float = 0.0
    confidence: Confidence
    source: Optional[str] = None
    note: Optional[str] = None

    @model_validator(mode="after")
    def _sourced(self) -> "GhgFactor":
        if self.confidence != "estimate" and not self.source:
            raise ValueError(f"{self.confidence} factor needs a source")
        return self

    def kg_co2e(self, gwp: "FactorTable", co2_multiplier: float = 1.0) -> float:
        return self.kg_co2 * co2_multiplier + (self.g_ch4 * gwp["CH4"] + self.g_n2o * gwp["N2O"]) / 1000


def _expect_unit(name: str, item, unit: str) -> None:
    if item.unit != unit:
        raise ValueError(f"{name}: expected unit {unit!r}, got {item.unit!r}")


def _expect_per(name: str, item: GhgFactor, per: str) -> None:
    if item.per != per:
        raise ValueError(f"{name}: expected per {per!r}, got {item.per!r}")


class EmissionFactors(_Strict):
    grid_intensity: FactorTable
    gwp: FactorTable
    heating_fuels: Dict[HeatingFuel, GhgFactor]
    heat_content: FactorTable
    gasoline: GhgFactor
    vehicle_ch4_n2o: Dict[Literal["car", "light_truck"], GhgFactor]
    fuel_economy: FactorTable
    ev_efficiency: Factor
    air_travel: Dict[Literal["medium_haul", "long_haul"], GhgFactor]
    radiative_forcing: Factor
    diet: FactorTable

    @model_validator(mode="after")
    def _check(self) -> "EmissionFactors":
        _expect_unit("grid_intensity", self.grid_intensity, "lb CO2e/MWh")
        _expect_unit("gwp", self.gwp, "kg CO2e/kg")
        _expect_unit("heat_content", self.heat_content, "mmBtu/gallon")
        _expect_unit("fuel_economy", self.fuel_economy, "mi/gallon")
        _expect_unit("ev_efficiency", self.ev_efficiency, "kWh/mi")
        _expect_unit("radiative_forcing", self.radiative_forcing, "x aviation CO2")
        _expect_unit("diet", self.diet, "kg CO2e/person/day")
        _expect_per("heating_fuels.natural_gas", self.heating_fuels[HeatingFuel.NATURAL_GAS], "mmBtu")
        for fuel in (HeatingFuel.HEATING_OIL, HeatingFuel.PROPANE):
            _expect_per(f"heating_fuels.{fuel.value}", self.heating_fuels[fuel], "gallon")
        _expect_per("gasoline", self.gasoline, "gallon")
        for name, f in self.vehicle_ch4_n2o.items():
            _expect_per(f"vehicle_ch4_n2o.{name}", f, "vehicle-mile")
        for name, f in self.air_travel.items():
            _expect_per(f"air_travel.{name}", f, "passenger-mile")
        if "US_AVG" not in self.grid_intensity.values:
            raise ValueError("grid_intensity needs a US_AVG row")
        if set(self.gwp.values) != {"CH4", "N2O"}:
            raise ValueError("gwp must define CH4 and N2O")
        if set(self.heating_fuels) != set(COMBUSTION_FUELS):
            raise ValueError(f"heating_fuels must cover exactly {[f.value for f in COMBUSTION_FUELS]}")
        if set(self.heat_content.values) != {"heating_oil", "propane"}:
            raise ValueError("heat_content must define heating_oil and propane")
        if set(self.vehicle_ch4_n2o) != {"car", "light_truck"}:
            raise ValueError("vehicle_ch4_n2o must define car and light_truck")
        if set(self.fuel_economy.values) != {v.value for v in GASOLINE_VEHICLES}:
            raise ValueError("fuel_economy must cover every gasoline vehicle")
        if set(self.air_travel) != {"medium_haul", "long_haul"}:
            raise ValueError("air_travel must define medium_haul and long_haul")
        if set(self.diet.values) != {d.value for d in Diet}:
            raise ValueError("diet must cover every Diet")
        return self


class TypicalUsage(_Strict):
    electricity_by_home: FactorTable
    heating_by_home: FactorTable
    flight_distance_one_way: FactorTable
    miles_per_day_per_driver: FactorTable

    @model_validator(mode="after")
    def _check(self) -> "TypicalUsage":
        _expect_unit("flight_distance_one_way", self.flight_distance_one_way, "mi")
        if set(self.flight_distance_one_way.values) != {"short_haul", "long_haul"}:
            raise ValueError("flight_distance_one_way must define short_haul and long_haul")
        return self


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
            if isinstance(obj, (Factor, FactorTable, GhgFactor)):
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
        unused = sorted(set(self.sources) - set(cited))
        if unused:
            raise ValueError(f"sources never cited (remove them): {unused}")
        if self.inference.grid_region not in self.emission.grid_intensity.values:
            raise ValueError("inference.grid_region must be a grid_intensity key")
        return self

    # ---- derived factors: published values converted to the units the calculator uses ----

    @property
    def regions(self) -> Dict[str, float]:
        """Grid intensity by region, kg CO2e/kWh."""
        return {r: self.grid(r) for r in self.emission.grid_intensity.values}

    def grid(self, region: str) -> float:
        """kg CO2e/kWh, from eGRID's lb CO2e/MWh."""
        return self.emission.grid_intensity[region] * KG_PER_LB / KWH_PER_MWH

    def heating_kg_co2e_per_unit(self, fuel: HeatingFuel) -> float:
        """kg CO2e per therm (natural gas) or per gallon (oil, propane)."""
        ef = self.emission
        per_published_unit = ef.heating_fuels[fuel].kg_co2e(ef.gwp)
        return per_published_unit * MMBTU_PER_THERM if fuel == HeatingFuel.NATURAL_GAS else per_published_unit

    def fuel_units_per_therm(self, fuel: HeatingFuel) -> float:
        """Therms of heat → the fuel's own unit (therms for gas, gallons for oil and propane)."""
        if fuel == HeatingFuel.NATURAL_GAS:
            return 1.0
        return MMBTU_PER_THERM / self.emission.heat_content[fuel.value]

    def gasoline_kg_co2e_per_mile(self, vehicle: Vehicle) -> float:
        ef = self.emission
        per_gallon = ef.gasoline.kg_co2e(ef.gwp)
        vehicle_class = "light_truck" if vehicle == Vehicle.GAS_TRUCK else "car"
        per_mile_ch4_n2o = ef.vehicle_ch4_n2o[vehicle_class].kg_co2e(ef.gwp)
        return per_gallon / ef.fuel_economy[vehicle.value] + per_mile_ch4_n2o

    def flight_kg_co2e_per_round_trip(self, kind: str) -> float:
        """kind: 'short_haul' (EPA medium-haul band) or 'long_haul'. Includes radiative forcing on CO2."""
        ef = self.emission
        band = "medium_haul" if kind == "short_haul" else "long_haul"
        per_mile = ef.air_travel[band].kg_co2e(ef.gwp, co2_multiplier=ef.radiative_forcing.value)
        return 2 * self.assumptions.typical_usage.flight_distance_one_way[kind] * per_mile

    def diet_kg_co2e_per_year(self, diet: Diet) -> float:
        return self.emission.diet[diet.value] * DAYS_PER_YEAR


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
