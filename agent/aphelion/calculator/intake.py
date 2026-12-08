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

from .estimate import Profile, load_factors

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
    grid = load_factors()["electricity"]["grid_intensity"]
    states = sorted((code for code in grid if code in STATE_NAMES), key=STATE_NAMES.__getitem__)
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

# What "Not sure" (or no answer) means for each field, with a human-readable note.
DEFAULTS: Dict[str, Tuple[str, str]] = {
    "region": ("US_AVG", "US average electricity grid"),
    "household_size": ("2", "2 people in the household (US average ≈ 2.5)"),
    "home_size": (NOT_SURE, "typical US home energy use"),
    "heating_fuel": ("natural_gas", "natural gas heating (most common in the US)"),
    "vehicle": ("gas_car", "a gas car"),
    "miles": (NOT_SURE, "about 37 miles/day (US average per driver)"),
    "short_haul_flights": ("1", "1 short round-trip flight"),
    "long_haul_flights": ("0", "no long flights"),
    "diet": ("average", "a diet with some meat"),
}

_FIELD_OPTIONS: Dict[str, List[str]] = {
    fld["id"]: [o["value"] for o in fld["options"]] for q in QUESTIONS for fld in q["fields"]
}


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
    resolved: Dict[str, str] = {}
    assumptions: List[Dict[str, str]] = []
    for fid, options in _FIELD_OPTIONS.items():
        value = answers.get(fid, NOT_SURE)
        if value not in options:
            raise ValueError(f"invalid option {value!r} for {fid}")
        if value == NOT_SURE:
            value, note = DEFAULTS[fid]
            assumptions.append({"field": fid, "assumed": note})
        resolved[fid] = value
    return resolved, assumptions


def profile_from_answers(answers: Dict[str, str]) -> IntakeResult:
    """Map button answers ({field_id: option value}) to a Profile plus assumptions."""
    a, assumptions = _resolve(answers)
    usage = load_factors()["typical_usage"]

    fuel = a["heating_fuel"]
    heating_units = 0.0
    if fuel in usage["heating_units_per_therm"]:
        therms = usage["heating_therms_per_month"][a["home_size"]]
        heating_units = therms * usage["heating_units_per_therm"][fuel]

    vehicle = a["vehicle"]
    miles = 0.0 if vehicle == "none" else float(usage["miles_per_day"][a["miles"]])

    profile = Profile(
        region=a["region"],
        household_size=int(a["household_size"]),
        electricity_kwh_per_month=float(usage["electricity_kwh_per_month"][a["home_size"]]),
        heating_fuel=fuel,
        heating_units_per_month=round(heating_units, 1),
        vehicle=vehicle,
        miles_per_day=miles,
        short_haul_flights=int(a["short_haul_flights"]),
        long_haul_flights=int(a["long_haul_flights"]),
        diet=a["diet"],
    )
    profile.validate()
    # Don't surface assumptions that had no effect (e.g. miles when the user doesn't drive).
    if vehicle == "none":
        assumptions = [x for x in assumptions if x["field"] != "miles"]
    return IntakeResult(profile=profile, assumptions=assumptions)
