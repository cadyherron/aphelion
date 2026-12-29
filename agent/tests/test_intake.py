import pytest

from aphelion.calculator import QUESTIONS, estimate, factors, profile_from_answers
from aphelion.calculator.intake import NOT_SURE

ALL_FIELDS = [fld["id"] for q in QUESTIONS for fld in q["fields"]]


def test_five_questions_each_with_not_sure():
    assert len(QUESTIONS) == 5
    for q in QUESTIONS:
        for fld in q["fields"]:
            assert NOT_SURE in [o["value"] for o in fld["options"]]


def test_state_picker_lists_every_state():
    region = next(f for q in QUESTIONS for f in q["fields"] if f["id"] == "region")
    assert region["input"] == "search"
    values = [o["value"] for o in region["options"]]
    assert len(values) == 53  # 50 states + DC + PR + "Not sure"
    assert values[-1] == NOT_SURE
    labels = [o["label"] for o in region["options"][:-1]]
    assert labels == sorted(labels)


def test_button_labels_are_short():
    # Long text belongs in `detail`, not on the button face. (Search pickers aren't buttons.)
    for q in QUESTIONS:
        for fld in q["fields"]:
            if fld.get("input") == "search":
                continue
            for o in fld["options"]:
                assert len(o["label"]) <= 22, o


def test_every_field_has_a_default():
    defaults = factors().assumptions.not_sure_defaults
    assert set(ALL_FIELDS) <= set(defaults)


def test_empty_answers_all_not_sure_produce_valid_estimate():
    result = profile_from_answers({})
    assert {a["field"] for a in result.assumptions} == set(ALL_FIELDS)
    total = estimate(result.profile).total
    assert 3_000 < total < 20_000


def test_fully_answered_has_no_assumptions():
    answers = {
        "region": "CA",
        "household_size": "2",
        "home_size": "apartment",
        "heating_fuel": "heating_oil",
        "vehicle": "hybrid",
        "miles": "commute",
        "short_haul_flights": "2",
        "long_haul_flights": "0",
        "diet": "vegan",
    }
    result = profile_from_answers(answers)
    assert result.assumptions == []
    p = result.profile
    assert p.electricity_kwh_per_month == 500
    assert p.heating_units_per_month == pytest.approx(25 * 0.722, abs=0.1)
    assert p.miles_per_day == 25


def test_non_driver_ignores_miles_and_its_assumption():
    result = profile_from_answers({"vehicle": "none"})
    assert result.profile.miles_per_day == 0
    assert "miles" not in {a["field"] for a in result.assumptions}


def test_electric_heating_adds_no_fuel():
    result = profile_from_answers({"heating_fuel": "electric", "home_size": "large_house"})
    assert result.profile.heating_units_per_month == 0
    assert estimate(result.profile).heating == 0


@pytest.mark.parametrize("bad", [{"region": "Mars"}, {"diet": "carnivore"}, {"favorite_color": "green"}])
def test_rejects_invalid_answers(bad):
    with pytest.raises(ValueError):
        profile_from_answers(bad)
