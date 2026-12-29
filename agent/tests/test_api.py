import pytest
from fastapi.testclient import TestClient

from aphelion.api import MAX_TURNS, MSG_DAILY, MSG_PER_IP, MSG_UNAVAILABLE, app, get_model_client, get_rate_limiter
from aphelion.calculator import PERSONAS
from aphelion.model_client import ModelUnavailable
from aphelion.ratelimit import RateLimiter

from fakes import ScriptedClient, text, tool_call

PROFILE = PERSONAS["city_renter"]["profile"].to_dict()


@pytest.fixture
def client():
    # Fresh, generous limiter per test so tests don't share rate-limit state.
    app.dependency_overrides[get_rate_limiter] = lambda: RateLimiter(per_ip_per_minute=100, daily_limit=1000)
    yield TestClient(app)
    app.dependency_overrides.clear()


CHAT = {"profile": PROFILE, "messages": [{"role": "user", "content": "hi"}]}


def test_chat_per_ip_rate_limit(client):
    limiter = RateLimiter(per_ip_per_minute=2, daily_limit=1000)
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    use_model([text("a"), text("b")])
    assert client.post("/chat", json=CHAT).status_code == 200
    assert client.post("/chat", json=CHAT).status_code == 200
    resp = client.post("/chat", json=CHAT)
    assert resp.status_code == 429
    assert resp.json()["detail"] == MSG_PER_IP
    assert int(resp.headers["retry-after"]) > 0


def test_chat_daily_limit(client):
    limiter = RateLimiter(per_ip_per_minute=100, daily_limit=1)
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    use_model([text("a")])
    assert client.post("/chat", json=CHAT).status_code == 200
    resp = client.post("/chat", json=CHAT, headers={"x-forwarded-for": "198.51.100.7"})
    assert resp.status_code == 429 and resp.json()["detail"] == MSG_DAILY


def test_invalid_chat_does_not_consume_limit(client):
    limiter = RateLimiter(per_ip_per_minute=1, daily_limit=1000)
    app.dependency_overrides[get_rate_limiter] = lambda: limiter
    use_model([text("ok")])
    bad = {"profile": {"region": "Mars"}, "messages": [{"role": "user", "content": "hi"}]}
    assert client.post("/chat", json=bad).status_code == 422
    assert client.post("/chat", json=CHAT).status_code == 200


def test_provider_out_of_credits_is_friendly_503(client):
    class Broke:
        def complete(self, messages, tools=None):
            raise ModelUnavailable("provider returned 402")

    app.dependency_overrides[get_model_client] = lambda: Broke()
    resp = client.post("/chat", json=CHAT)
    assert resp.status_code == 503 and resp.json()["detail"] == MSG_UNAVAILABLE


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
    assert client.post("/estimate", json={"profile": PROFILE}).json()["flights"] == 4520  # 2 short + 2 long


def test_estimate_rejects_bad_profile(client):
    assert client.post("/estimate", json={"profile": {"region": "Mars"}}).status_code == 422


def test_chat_round_trip(client):
    use_model([tool_call("simulate_change", '{"long_haul_flights": 1}'), text("Skipping one long trip saves about 2 t.")])
    resp = client.post("/chat", json={"profile": PROFILE, "messages": [{"role": "user", "content": "help"}]})
    assert resp.status_code == 200
    body = resp.json()
    assert body["reply"].startswith("Skipping")
    assert body["tool_calls"][0]["result"]["delta_kg_per_year"] == -1950  # one long-haul round trip


def test_chat_returns_inference_footprint(client):
    use_model([text("hi", output_tokens=2000)])
    f = client.post("/chat", json=CHAT).json()["footprint"]
    assert f["output_tokens"] == 2000
    assert f["wh_low"] == pytest.approx(0.06) and f["wh_high"] == pytest.approx(0.3)


def test_chat_requires_last_message_from_user(client):
    use_model([])
    msgs = [{"role": "user", "content": "hi"}, {"role": "assistant", "content": "hello"}]
    assert client.post("/chat", json={"profile": PROFILE, "messages": msgs}).status_code == 422


def test_chat_turn_cap(client):
    use_model([])
    msgs = [{"role": "user", "content": "hi"}] * (MAX_TURNS + 1)
    assert client.post("/chat", json={"profile": PROFILE, "messages": msgs}).status_code == 422


def test_chat_without_api_key_is_503(client, monkeypatch):
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    monkeypatch.delenv("TOGETHER_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_PROFILE", raising=False)
    from aphelion import api

    api._default_client.cache_clear()
    resp = client.post("/chat", json={"profile": PROFILE, "messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 503
    assert "TOGETHER_API_KEY" in resp.json()["detail"]
    api._default_client.cache_clear()


def test_chat_with_unknown_profile_is_503(client, monkeypatch):
    monkeypatch.setenv("MODEL_PROFILE", "nope")
    from aphelion import api

    api._default_client.cache_clear()
    resp = client.post("/chat", json={"profile": PROFILE, "messages": [{"role": "user", "content": "hi"}]})
    assert resp.status_code == 503
    api._default_client.cache_clear()


def test_model_endpoint_shows_public_labels_only(client, monkeypatch):
    monkeypatch.delenv("MODEL_PROFILE", raising=False)
    body = client.get("/model").json()
    assert body == {"model": "MiniMax-M3.1-Flash", "provider": "Together AI", "open_weight": True}
    monkeypatch.setenv("MODEL_PROFILE", "nope")
    assert client.get("/model").status_code == 503
