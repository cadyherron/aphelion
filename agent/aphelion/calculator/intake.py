"""The 5 intake questions as clickable button groups, and the mapping from answers to a Profile.

Each field renders as a row of buttons (single select). Options have a short
`label` for the button face and an optional `detail` line underneath. A field
with `"input": "search"` (the state question) renders as a type-ahead picker instead.

Every question offers a "Not sure" option. Instead of failing or guessing silently,
a "Not sure" answer (or a missing one) falls back to a typical value and is recorded
in `assumptions` so the UI and the coach can tell the user what was assumed and
invite them to refine it.

This module is the single source of truth for the options: the API serves
QUESTIONS to the frontend, which renders them as-is.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from .estimate import validate
from .factors import factors
from .model import COMBUSTION_FUELS, HeatingFuel, Profile, Vehicle

NOT_SURE = "not_sure"


def _opt(value: str, label: str, detail: str = "") -> Dict[str, str]:
    opt = {"value": value, "label": label}
    if detail:
        opt["detail"] = detail
    return opt


NOT_SURE_OPT = _opt(NOT_SURE, "Not sure")

STATE_NAMES: Dict[str, str] = {
    "AL": "Alabama", "AK": "Alaska", "AZ": "Arizona", "AR": "Arkansas", "CA": "California",
    "CO": "Colorado", "CT": "Connecticut", "DE": "Delaware", "DC": "District of Columbia",
    "FL": "Florida", "GA": "Georgia", "HI": "Hawaii", "ID": "Idaho", "IL": "Illinois",
    "IN": "Indiana", "IA": "Iowa", "KS": "Kansas", "KY": "Kentucky", "LA": "Louisiana",
    "ME": "Maine", "MD": "Maryland", "MA": "Massachusetts", "MI": "Michigan", "MN": "Minnesota",
    "MS": "Mississippi", "MO": "Missouri", "MT": "Montana", "NE": "Nebraska", "NV": "Nevada",
    "NH": "New Hampshire", "NJ": "New Jersey", "NM": "New Mexico", "NY": "New York",
    "NC": "North Carolina", "ND": "North Dakota", "OH": "Ohio", "OK": "Oklahoma", "OR": "Oregon",
    "PA": "Pennsylvania", "PR": "Puerto Rico", "RI": "Rhode Island", "SC": "South Carolina",
    "SD": "South Dakota", "TN": "Tennessee", "TX": "Texas", "UT": "Utah", "VT": "Vermont",
    "VA": "Virginia", "WA": "Washington", "WV": "West Virginia", "WI": "Wisconsin", "WY": "Wyoming",
}


def _region_options() -> List[Dict[str, str]]:
    # Every state with a grid factor, alphabetical by name; "Not sure" (→ US average) last.
    states = sorted((code for code in factors().regions if code in STATE_NAMES), key=STATE_NAMES.__getitem__)
    return [_opt(code, STATE_NAMES[code]) for code in states] + [_opt(NOT_SURE, "Not sure / outside the US")]


QUESTIONS: List[Dict[str, Any]] = [
    {
        "id": "home",
        "prompt": "About your home",
        "fields": [
            {
                "id": "region",
                "label": "Which state do you live in?",
                # Too many options for buttons: the frontend renders a type-ahead picker.
                "input": "search",
                "placeholder": "Start typing your state…",
                "options": _region_options(),
            },
            {
                "id": "household_size",
                "label": "How many people live in your household?",
                "options": [_opt("1", "Just me"), _opt("2", "2"), _opt("3", "3"), _opt("4", "4"), _opt("5", "5 or more"), NOT_SURE_OPT],
            },
            {
                "id": "home_size",
                "label": "What kind of home?",
                "options": [
                    _opt("apartment", "Apartment / condo"),
                    _opt("small_house", "Small / medium house"),
                    _opt("large_house", "Large house"),
                    NOT_SURE_OPT,
                ],
            },
        ],
    },
    {
        "id": "heating",
        "prompt": "How is your home heated?",
        "fields": [
            {
                "id": "heating_fuel",
                "label": "Heating",
                "options": [
                    _opt("natural_gas", "Natural gas"),
                    _opt("heating_oil", "Heating oil"),
                    _opt("propane", "Propane"),
                    _opt("electric", "Electric / heat pump"),
                    _opt("none", "No heating"),
                    NOT_SURE_OPT,
                ],
            }
        ],
    },
    {
        "id": "driving",
        "prompt": "How do you get around?",
        "fields": [
            {
                "id": "vehicle",
                "label": "Main vehicle",
                "options": [
                    _opt("gas_car", "Gas car"),
                    _opt("gas_truck", "Pickup / SUV"),
                    _opt("hybrid", "Hybrid"),
                    _opt("ev", "Electric"),
                    _opt("none", "I don't drive"),
                    NOT_SURE_OPT,
                ],
            },
            {
                "id": "miles",
                "label": "How much do you drive on a typical day?",
                "options": [
                    _opt("rarely", "Rarely", "under 5 mi/day"),
                    _opt("some", "Errands", "5–15 mi/day"),
                    _opt("commute", "Daily commute", "15–35 mi/day"),
                    _opt("a_lot", "A lot", "35+ mi/day"),
                    NOT_SURE_OPT,
                ],
            },
        ],
    },
    {
        "id": "flights",
        "prompt": "Round-trip flights in a typical year",
        "fields": [
            {
                "id": "short_haul_flights",
                "label": "Short flights (under ~3 hours)",
                "options": [_opt("0", "None"), _opt("1", "1"), _opt("2", "2"), _opt("3", "3–4"), _opt("6", "5 or more"), NOT_SURE_OPT],
            },
            {
                "id": "long_haul_flights",
                "label": "Long flights (cross-country or international)",
                "options": [_opt("0", "None"), _opt("1", "1"), _opt("2", "2"), _opt("3", "3–4"), _opt("6", "5 or more"), NOT_SURE_OPT],
            },
        ],
    },
    {
        "id": "diet",
        "prompt": "How would you describe your diet?",
        "fields": [
            {
                "id": "diet",
                "label": "Diet",
                "options": [
                    _opt("heavy_meat", "Meat most meals"),
                    _opt("average", "Some meat"),
                    _opt("vegetarian", "Vegetarian"),
                    _opt("vegan", "Vegan"),
                    NOT_SURE_OPT,
                ],
            }
        ],
    },
]

_FIELD_OPTIONS: Dict[str, List[str]] = {
    fld["id"]: [o["value"] for o in fld["options"]] for q in QUESTIONS for fld in q["fields"]
}
_LABELS: Dict[str, Dict[str, str]] = {
    fld["id"]: {o["value"]: o["label"] for o in fld["options"]} for q in QUESTIONS for fld in q["fields"]
}


def _assumption_note(field_id: str, value: str) -> str:
    """Human-readable explanation of a 'Not sure' default, generated from the data."""
    a = factors().assumptions
    label = _LABELS[field_id].get(value, value)
    if field_id == "region":
        return "US average electricity grid"
    if field_id == "household_size":
        return f"{a.us_average.household_size.value:g} people per household (US average)"
    if field_id == "home_size":
        return "typical US home energy use"
    if field_id == "heating_fuel":
        return f"{label.lower()} heating (most common in the US)"
    if field_id == "vehicle":
        return f"a {label.lower()}"
    if field_id == "miles":
        miles = a.typical_usage.miles_per_day_per_driver[value]
        return f"about {miles:g} miles/day (US average per driver)"
    if field_id in ("short_haul_flights", "long_haul_flights"):
        kind = "short" if field_id.startswith("short") else "long"
        n = int(value)
        return f"no {kind} flights" if n == 0 else f"{n} {kind} round-trip flight{'s' if n > 1 else ''}"
    if field_id == "diet":
        return f"a diet with {label.lower()}"
    raise KeyError(field_id)


def _check_defaults() -> None:
    defaults = factors().assumptions.not_sure_defaults
    missing = set(_FIELD_OPTIONS) - set(defaults)
    if missing:
        raise ValueError(f"not_sure_defaults missing: {sorted(missing)}")


_check_defaults()


def _household_size(value: str) -> float:
    if value == "us_average":
        return factors().assumptions.us_average.household_size.value
    return float(value)


@dataclass
class IntakeResult:
    profile: Profile
    assumptions: List[Dict[str, str]] = field(default_factory=list)

    def to_dict(self) -> Dict[str, Any]:
        return {"profile": self.profile.to_dict(), "assumptions": self.assumptions}


def _resolve(answers: Dict[str, str]) -> Tuple[Dict[str, str], List[Dict[str, str]]]:
    unknown = set(answers) - set(_FIELD_OPTIONS)
    if unknown:
        raise ValueError(f"unknown intake fields: {sorted(unknown)}")
    defaults = factors().assumptions.not_sure_defaults
    resolved: Dict[str, str] = {}
    assumptions: List[Dict[str, str]] = []
    for fid, options in _FIELD_OPTIONS.items():
        value = answers.get(fid, NOT_SURE)
        if value not in options:
            raise ValueError(f"invalid option {value!r} for {fid}")
        if value == NOT_SURE:
            value = defaults[fid]
            assumptions.append({"field": fid, "assumed": _assumption_note(fid, value)})
        resolved[fid] = value
    return resolved, assumptions


def profile_from_answers(answers: Dict[str, str]) -> IntakeResult:
    """Map button answers ({field_id: option value}) to a Profile plus assumptions."""
    a, assumptions = _resolve(answers)
    usage = factors().assumptions.typical_usage

    fuel = a["heating_fuel"]
    heating_units = 0.0
    if fuel in {f.value for f in COMBUSTION_FUELS}:
        heating_units = usage.heating_by_home[a["home_size"]] * factors().fuel_units_per_therm(HeatingFuel(fuel))

    vehicle = a["vehicle"]
    miles = 0.0 if vehicle == Vehicle.NONE else usage.miles_per_day_per_driver[a["miles"]]

    profile = Profile(
        region=a["region"],
        household_size=_household_size(a["household_size"]),
        electricity_kwh_per_month=usage.electricity_by_home[a["home_size"]],
        heating_fuel=fuel,
        heating_units_per_month=round(heating_units, 1),
        vehicle=vehicle,
        miles_per_day=miles,
        short_haul_flights=int(a["short_haul_flights"]),
        long_haul_flights=int(a["long_haul_flights"]),
        diet=a["diet"],
    )
    validate(profile)
    # Don't surface assumptions that had no effect (e.g. miles when the user doesn't drive).
    if vehicle == Vehicle.NONE:
        assumptions = [x for x in assumptions if x["field"] != "miles"]
    return IntakeResult(profile=profile, assumptions=assumptions)
