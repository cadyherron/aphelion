import json

import pytest
from pydantic import ValidationError

from aphelion.calculator.factors import DATA_DIR, EmissionFactors, Factor, factors


def _emission_json() -> dict:
    return json.loads((DATA_DIR / "emission_factors.json").read_text())


def test_data_files_load():
    f = factors()
    assert f.grid("US_AVG") > 0
    assert f.sources["egrid2023"].publisher == "US EPA"


def test_every_cited_source_exists():
    # Enforced at load time; this documents it.
    assert {"egrid2023", "scarborough2014"} <= set(factors().sources)


def test_wrong_unit_fails_fast():
    data = _emission_json()
    data["diet"]["unit"] = "kg CO2e/person/year"  # values are per day
    with pytest.raises(ValidationError, match="expected unit"):
        EmissionFactors.model_validate(data)


def test_missing_factor_for_an_option_fails_fast():
    data = _emission_json()
    del data["diet"]["values"]["vegan"]
    with pytest.raises(ValidationError, match="diet must cover"):
        EmissionFactors.model_validate(data)


def test_published_factor_requires_a_source():
    with pytest.raises(ValidationError, match="needs a source"):
        Factor(value=1.0, unit="x", confidence="published")
    Factor(value=1.0, unit="x", confidence="estimate")  # estimates may be unsourced


def test_unknown_keys_are_rejected():
    data = _emission_json()
    data["gasoline"]["vale"] = 1  # typo
    with pytest.raises(ValidationError):
        EmissionFactors.model_validate(data)
