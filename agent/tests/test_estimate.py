import pytest

from aphelion.calculator import PERSONAS, Profile, estimate, factors, profile_from_dict, simulate_change

GRID = factors().regions

# ---- Expected values computed by hand from the published inputs (independent of the calculator).
# If a data file changes, update the matching line here and say why in the commit.
LB = 0.45359237
GRID_US = 770.884 * LB / 1000  # eGRID2023 US, lb/MWh → kg/kWh ≈ 0.3497
GRID_NY = 466.616 * LB / 1000  # ≈ 0.2117
GRID_OH = 1068.27 * LB / 1000  # ≈ 0.4846
GRID_ME = 316.835 * LB / 1000  # ≈ 0.1437
GAS_PER_THERM = (53.06 + (1 * 28 + 0.1 * 265) / 1000) * 0.1  # EPA Hub T1 per mmBtu, GWP 28/265 ≈ 5.311
OIL_PER_GAL = 10.21 + (0.41 * 28 + 0.08 * 265) / 1000  # ≈ 10.243
CAR_PER_MILE = 8.78 / 25 + (0.005 * 28 + 0.0014 * 265) / 1000  # gasoline T2 ÷ mpg + T3 CH4/N2O ≈ 0.3517
TRUCK_PER_MILE = 8.78 / 18 + (0.0079 * 28 + 0.0012 * 265) / 1000  # ≈ 0.4883
SHORT_FLIGHT = 2 * 700 * (0.129 * 1.7 + (0.0006 * 28 + 0.0041 * 265) / 1000)  # T10 medium haul, RF 1.7 ≈ 309
LONG_FLIGHT = 2 * 3500 * (0.163 * 1.7 + (0.0006 * 28 + 0.0052 * 265) / 1000)  # T10 long haul ≈ 1950
DIET_AVERAGE, DIET_VEGETARIAN, DIET_HEAVY_MEAT = 5.63 * 365, 3.81 * 365, 7.19 * 365  # Scarborough 2014


def test_empty_profile_is_diet_only():
    e = estimate(Profile())
    assert e.total == pytest.approx(DIET_AVERAGE)


def test_derived_factors_match_hand_calculation():
    f = factors()
    from aphelion.calculator import HeatingFuel, Vehicle

    assert f.grid("US_AVG") == pytest.approx(GRID_US)
    assert f.heating_kg_co2e_per_unit(HeatingFuel.NATURAL_GAS) == pytest.approx(GAS_PER_THERM)
    assert f.heating_kg_co2e_per_unit(HeatingFuel.HEATING_OIL) == pytest.approx(OIL_PER_GAL)
    assert f.fuel_units_per_therm(HeatingFuel.HEATING_OIL) == pytest.approx(0.1 / 0.138)
    assert f.gasoline_kg_co2e_per_mile(Vehicle.GAS_CAR) == pytest.approx(CAR_PER_MILE)
    assert f.gasoline_kg_co2e_per_mile(Vehicle.GAS_TRUCK) == pytest.approx(TRUCK_PER_MILE)
    assert f.flight_kg_co2e_per_round_trip("short_haul") == pytest.approx(SHORT_FLIGHT)
    assert f.flight_kg_co2e_per_round_trip("long_haul") == pytest.approx(LONG_FLIGHT)


def test_electricity_split_by_household():
    one = estimate(Profile(electricity_kwh_per_month=1000, household_size=1))
    two = estimate(Profile(electricity_kwh_per_month=1000, household_size=2))
    assert one.electricity == pytest.approx(1000 * 12 * GRID["US_AVG"])
    assert two.electricity == pytest.approx(one.electricity / 2)


def test_ev_uses_grid_intensity():
    e = estimate(Profile(region="WA", vehicle="ev", miles_per_day=15))
    assert e.driving == pytest.approx(15 * 365 * 0.30 * GRID["WA"])


def test_display_values_round_to_10_kg():
    d = estimate(PERSONAS["suburban_commuter"]["profile"]).to_dict()
    assert all(isinstance(v, int) and v % 10 == 0 for v in d.values())
    r = simulate_change(PERSONAS["suburban_commuter"]["profile"], {"vehicle": "ev"})
    assert r["delta_kg_per_year"] % 10 == 0 and isinstance(r["delta_pct"], int)


def test_grid_covers_all_states_dc_and_pr():
    # 50 states + DC + PR + US average, from eGRID2023.
    assert len(GRID) == 53
    assert GRID["VT"] < GRID["US_AVG"] < GRID["WV"]


# Persona totals (kg CO2e/person/yr): electricity + heating + driving + flights + diet.
# Inputs are the intake buckets the personas' answers map to (assumptions.json):
# small house 850 kWh + 42 therms; apartment 500 kWh; large house 1,300 kWh + 67 therms;
# commute 25 mi/day; a lot 50 mi/day; oil gallons = therms × 0.1 mmBtu ÷ 0.138 mmBtu/gal.
@pytest.mark.parametrize(
    "persona,expected",
    [
        ("suburban_commuter",  # Ohio, 3 people, small house, gas heat, gas car, commute, 2 short flights
         850 * 12 * GRID_OH / 3 + 42 * 12 * GAS_PER_THERM / 3 + 25 * 365 * CAR_PER_MILE + 2 * SHORT_FLIGHT + DIET_AVERAGE),
        ("city_renter",  # New York, alone, apartment, electric heat, no car, 2 short + 2 long flights
         500 * 12 * GRID_NY + 0 + 0 + 2 * SHORT_FLIGHT + 2 * LONG_FLIGHT + DIET_VEGETARIAN),
        ("rural_homeowner",  # Maine, 2 people, large house, oil heat, pickup, a lot, no flights
         1300 * 12 * GRID_ME / 2 + 67 * 0.1 / 0.138 * 12 * OIL_PER_GAL / 2 + 50 * 365 * TRUCK_PER_MILE + 0 + DIET_HEAVY_MEAT),
    ],
)
def test_persona_totals(persona, expected):
    assert estimate(PERSONAS[persona]["profile"]).total == pytest.approx(expected, abs=1)


def test_personas_are_complete_intake_answers():
    from aphelion.calculator import QUESTIONS, profile_from_answers

    options = {f["id"]: {o["value"] for o in f["options"]} for q in QUESTIONS for f in q["fields"]}
    for pid, p in PERSONAS.items():
        for field_id, value in p["answers"].items():
            assert value in options[field_id] and value != "not_sure", (pid, field_id)
        # Same code path as a real user, with nothing assumed.
        result = profile_from_answers(p["answers"])
        assert result.profile == p["profile"] and result.assumptions == []


def test_personas_are_plausible():
    # Scope excludes goods/services, so totals should sit below the ~15 t US per-capita average.
    for p in PERSONAS.values():
        assert 3_000 < estimate(p["profile"]).total < 20_000


def test_us_average_benchmark():
    from aphelion.calculator import us_average

    avg = us_average()
    # Same 5 categories only, so well below the ~15 t all-in US per-capita figure.
    assert 6_000 < avg.total < 12_000
    assert avg.driving > avg.flights


def test_simulate_change_switching_to_ev_reduces_emissions():
    p = PERSONAS["suburban_commuter"]["profile"]
    result = simulate_change(p, {"vehicle": "ev"})
    assert result["delta_kg_per_year"] < 0
    assert result["after"]["driving"] < result["before"]["driving"]


def test_simulate_change_rejects_unknown_field():
    with pytest.raises(ValueError):
        simulate_change(Profile(), {"teleport": True})


@pytest.mark.parametrize(
    "bad",
    [
        {"region": "Mars"},
        {"diet": "carnivore"},
        {"household_size": 0},
        {"miles_per_day": -5},
    ],
)
def test_validation(bad):
    with pytest.raises(ValueError):
        profile_from_dict(bad)
