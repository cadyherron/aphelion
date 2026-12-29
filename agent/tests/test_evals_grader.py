import json
from pathlib import Path

from aphelion.calculator import PERSONAS, simulate_change
from evals.grader import allowed_values, extract_figures, grade, is_grounded

SUBURBAN = PERSONAS["suburban_commuter"]["profile"]


def _sim(profile, change):
    return {"name": "simulate_change", "arguments": json.dumps(change), "result": simulate_change(profile, change)}


def test_extracts_kg_tonnes_and_percent():
    figs = extract_figures("Saves 1,880 kg (about 1.9 t, or 22%). Two trips, 3 tonnes, 5 percent.")
    assert [(f["kind"], f["value"]) for f in figs] == [
        ("kg", 1880), ("t", 1900), ("pct", 22), ("t", 3000), ("pct", 5)]


def test_ignores_non_footprint_numbers():
    assert extract_figures("Drive 25 miles a day, 850 kWh a month, in 2026.") == []


def test_tool_result_numbers_are_grounded():
    call = _sim(SUBURBAN, {"vehicle": "ev"})
    allowed = allowed_values(SUBURBAN, [call["result"]])
    delta = abs(call["result"]["delta_kg_per_year"])
    assert is_grounded({"kind": "kg", "value": delta}, allowed)
    assert is_grounded({"kind": "t", "value": round(delta / 1000, 1) * 1000}, allowed)  # "1.9 t"
    assert is_grounded({"kind": "pct", "value": abs(call["result"]["delta_pct"])}, allowed)


def test_invented_numbers_are_not_grounded():
    allowed = allowed_values(SUBURBAN, [_sim(SUBURBAN, {"vehicle": "ev"})["result"]])
    assert not is_grounded({"kind": "kg", "value": 777}, allowed)
    assert not is_grounded({"kind": "pct", "value": 61}, allowed)


def test_grade_passes_a_good_answer():
    call = _sim(SUBURBAN, {"vehicle": "ev"})
    d = abs(call["result"]["delta_kg_per_year"])
    reply = f"Switching to an EV saves about {d:,} kg CO2e a year."
    g = grade({"checks": {"tool_change": {"vehicle": "ev"}}}, SUBURBAN, reply, [call])
    assert g.passed and g.numbers_grounded == 1


def test_grade_flags_missing_tool_call_and_made_up_number():
    g = grade({"checks": {"tool_change": {"vehicle": "ev"}}}, SUBURBAN, "An EV saves 4,321 kg a year.", [])
    assert not g.checks["tool_change"] and not g.checks["numbers_grounded"]
    assert g.ungrounded == ["4,321 kg"]


def test_grade_numeric_tolerance_and_other_checks():
    call = _sim(SUBURBAN, {"miles_per_day": 12})
    case = {"checks": {"tool_change": {"miles_per_day": 12.5}, "mentions_any": ["driving"],
                       "not_contains": ["zero"], "asks_question": True}}
    g = grade(case, SUBURBAN, "Halving your driving helps. Want more ideas?", [call])
    assert g.checks == {"non_empty": True, "tool_change": True, "mentions_any": True,
                        "not_contains": True, "asks_question": True, "numbers_grounded": True}


def test_empty_fallback_reply_fails():
    g = grade({}, SUBURBAN, "Sorry, I lost my train of thought.", [], "Sorry, I lost my train of thought.")
    assert not g.checks["non_empty"]


def test_cases_file_is_valid():
    cases = json.loads((Path(__file__).parents[1] / "evals" / "cases.json").read_text())["cases"]
    assert len(cases) == 20 and len({c["id"] for c in cases}) == 20
    known = {"tool_change", "any_tool_change", "min_simulations", "mentions_any", "not_contains", "asks_question"}
    for c in cases:
        assert c["persona"] in PERSONAS
        assert set(c.get("checks", {})) <= known, c["id"]


def test_extracts_numbers_with_narrow_no_break_space_separators():
    figs = extract_figures("Your footprint (≈15 640 kg CO₂e) is 85 % higher.")
    assert [(f["kind"], f["value"]) for f in figs] == [("kg", 15640), ("pct", 85)]


def test_cited_published_context_is_allowed_but_counted():
    reply = "Per ICCT (2021), an EV's manufacturing emissions run about 30-50% higher than a gas car's."
    g = grade({}, SUBURBAN, reply, [])
    assert g.passed and g.numbers_cited == 1 and g.ungrounded == []


def test_uncited_claim_is_flagged():
    g = grade({}, SUBURBAN, "Washington's grid is roughly 70% hydro.", [])
    assert g.ungrounded == ["70%"]


def test_source_found_despite_abbreviation_periods():
    reply = "EPA and ICCT analyses find that in the U.S. a typical EV emits about 50-70% less over its life."
    assert grade({}, SUBURBAN, reply, []).numbers_cited == 1


def test_category_differences_from_us_average_are_grounded():
    from aphelion.calculator import estimate, us_average

    you, avg = estimate(SUBURBAN).to_dict(), us_average().to_dict()
    diff = abs(you["driving"] - avg["driving"])
    g = grade({}, SUBURBAN, f"You drive more: +{diff:,} kg versus the average.", [])
    assert g.ungrounded == []
