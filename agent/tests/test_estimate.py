import pytest

from aphelion.calculator import PERSONAS, Profile, estimate, load_factors, simulate_change

GRID = load_factors()["electricity"]["grid_intensity"]


def test_empty_profile_is_diet_only():
    e = estimate(Profile())
    assert e.total == pytest.approx(2060)


def test_electricity_split_by_household():
    one = estimate(Profile(electricity_kwh_per_month=1000, household_size=1))
    two = estimate(Profile(electricity_kwh_per_month=1000, household_size=2))
    assert one.electricity == pytest.approx(1000 * 12 * GRID["US_AVG"])
    assert two.electricity == pytest.approx(one.electricity / 2)


def test_bill_converts_to_kwh():
    e = estimate(Profile(electricity_bill_usd_per_month=170))
    assert e.electricity == pytest.approx(1000 * 12 * GRID["US_AVG"])


def test_ev_uses_grid_intensity():
    e = estimate(Profile(region="WA", vehicle="ev", miles_per_day=15))
    assert e.driving == pytest.approx(15 * 365 * 0.30 * GRID["WA"])


def test_grid_covers_all_states_dc_and_pr():
    # 50 states + DC + PR + US average, from eGRID2023.
    assert len(GRID) == 53
    assert GRID["VT"] < GRID["US_AVG"] < GRID["WV"]


# Hand-checked totals (kg CO2e/person/yr). If factors.json changes, recompute these.
# Grid (eGRID2023): US_AVG 0.3497, NY 0.2117 kg/kWh.
@pytest.mark.parametrize(
    "persona,expected",
    [
        # elec: kWh/mo × 12 × grid ÷ household; driving: miles/day × 365 ÷ mpg × 8.89 kg/gal
        ("suburban_commuter", 1398.8 + 1272.0 + 4542.8 + 600 + 2060),  # 1000×12×0.3497÷3
        ("city_renter", 1016.2 + 0 + 0 + 4600 + 1390),  # 400×12×0.2117
        ("rural_homeowner", 1888.4 + 3675.6 + 8112.1 + 0 + 2620),  # 900×12×0.3497÷2
    ],
)
def test_persona_totals(persona, expected):
    assert estimate(PERSONAS[persona]["profile"]).total == pytest.approx(expected, abs=1)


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
        Profile.from_dict(bad)
