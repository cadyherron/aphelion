import pytest
from pydantic import ValidationError

from aphelion.config import Settings
from aphelion.model_client import ModelError, OpenAICompatibleClient
from aphelion.model_profiles import DEFAULT_PROFILE, ModelProfile, get_profile, load_profiles


def _profile(**overrides) -> ModelProfile:
    base = dict(provider="groq", provider_label="Groq", base_url="https://example.test/v1",
                model="some/model", model_label="Some Model", max_tokens=1000)
    return ModelProfile(**{**base, **overrides})


def test_default_profile_exists_and_is_valid():
    assert DEFAULT_PROFILE in load_profiles()
    p = get_profile(DEFAULT_PROFILE)
    assert p.base_url.startswith("https://") and p.max_tokens > 0


def test_unknown_profile_lists_known_ones():
    with pytest.raises(KeyError, match="together-minimax"):
        get_profile("does-not-exist")


def test_key_prefers_provider_specific_then_generic():
    p = _profile()
    assert p.api_key({"GROQ_API_KEY": "g", "MODEL_API_KEY": "m"}) == "g"  # local evals: one key per provider
    assert p.api_key({"MODEL_API_KEY": "m"}) == "m"  # production: Terraform injects the active key
    assert p.api_key({}) is None


def test_keyless_provider_for_self_hosted():
    assert _profile(provider="none").api_key({}) == "not-needed"


def test_public_labels_have_no_endpoint_or_key():
    assert _profile().public() == {"model": "Some Model", "provider": "Groq", "open_weight": False}


def test_fireworks_profiles_registered():
    profiles = load_profiles()
    assert profiles["fireworks-minimax"].provider == "fireworks"
    # Same model on two providers, so provider comparisons hold quality constant.
    assert profiles["fireworks-minimax"].model_label == profiles["together-minimax"].model_label


@pytest.mark.parametrize("bad", [{"max_tokens": 0}, {"base_url": "ftp://x"}, {"provider": "Groq AI"}, {"extra": 1}])
def test_invalid_profiles_rejected(bad):
    with pytest.raises(ValidationError):
        _profile(**bad)


def test_client_uses_profile_settings(monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    client = OpenAICompatibleClient(Settings(model_profile="x"), profile=_profile(max_tokens=1234))
    assert client._model == "some/model" and client._max_tokens == 1234


def test_client_without_key_explains_which_variable(monkeypatch):
    monkeypatch.delenv("GROQ_API_KEY", raising=False)
    monkeypatch.delenv("MODEL_API_KEY", raising=False)
    with pytest.raises(ModelError, match="GROQ_API_KEY"):
        OpenAICompatibleClient(Settings(), profile=_profile())
