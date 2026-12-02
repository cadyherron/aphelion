import pytest
from fastapi.testclient import TestClient

from aphelion.api import MAX_TURNS, app, get_model_client
from aphelion.calculator import PERSONAS

from fakes import ScriptedClient, text, tool_call

PROFILE = PERSONAS["city_renter"]["profile"].to_dict()


@pytest.fixture
def client():
    yield TestClient(app)
    app.dependency_overrides.clear()


def use_model(script):
    fake = ScriptedClient(script)
    app.dependency_overrides[get_model_client] = lambda: fake
    return fake


def test_healthz(client):
    assert client.get("/healthz").json() == {"status": "ok"}


def test_questions_and_personas(client):
    assert len(client.get("/questions").json()) == 5
    personas = client.get("/personas").json()
    assert {p["id"] for p in personas} == set(PERSONAS)
    assert all(p["estimate"]["total"] > 0 for p in personas)


def test_intake_returns_profile_assumptions_and_estimate(client):
    body = client.post("/intake", json={"answers": {"diet": "vegan"}}).json()
    assert body["profile"]["diet"] == "vegan"
    assert "diet" not in {a["field"] for a in body["assumptions"]}
    assert body["estimate"]["total"] > 0


def test_benchmark(client):
    body = client.get("/benchmark").json()
    assert body["label"] == "Average American"
    assert body["estimate"]["total"] > 0


def test_intake_rejects_bad_option(client):
    assert client.post("/intake", json={"answers": {"diet": "carnivore"}}).status_code == 422


def test_estimate(client):
    assert client.post("/estimate", json={"profile": PROFILE}).json()["flights"] == 4600


def test_estimate_rejects_bad_profile(client):
    assert client.post("/estimate", json={"profile": {"region": "Mars"}}).status_code == 422


def test_chat_round_trip(client):
    use_model([tool_call("simulate_change", '{"long_haul_flights": 1}'), text("Skipping one long trip saves about 2 t.")])
    resp = client.post("/chat", json={"profile": PROFILE, "messages": [{"role": "user", "content": "help"}]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["reply"].startswith("Skipping")
    assert body["tool_calls"][0]["result"]["delta_kg_per_year"] == -2000


def test_chat_requires_last_message_from_user(client):
    use_model([])
    msgs = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    assert client.post("/chat", json={"profile": PROFILE, "messages": msgs}).status_code == 422


def test_chat_turn_cap(client):
    use_model([])
    msgs = [{"role": "user", "content": "hi"}] * (MAX_TURNS + 1)
    assert client.post("/chat", json={"profile": PROFILE, "messages": msgs}).status_code == 422


def test_chat_without_model_config_is_503(client, monkeypatch):
    monkeypatch.delenv("MODEL_BASE_URL", raising=False)
    from aphelion import api

    api._default_client.cache_clear()
    resp = client.post("/chat", json={"profile": PROFILE, "messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 503
