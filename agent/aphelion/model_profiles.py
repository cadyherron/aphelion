"""Named model profiles: everything that varies by model, in one reviewed file.

MODEL_PROFILE picks one at runtime (set by Terraform in production, .env locally).
Switching provider or model is a one-word config change; per-model quirks like a
reasoning model's large token budget live here instead of in scattered env vars.

API keys never live in this file. A profile's key is read from <PROVIDER>_API_KEY
(e.g. TOGETHER_API_KEY, handy for local evals with several providers), falling back
to MODEL_API_KEY (what Terraform injects in production for the active provider).
A provider of "none" means a keyless endpoint, such as self-hosted vLLM.
"""

import os
from functools import lru_cache
from pathlib import Path
from typing import Dict, Mapping, Optional

from pydantic import BaseModel, ConfigDict, Field

PROFILES_PATH = Path(__file__).with_name("model_profiles.json")
DEFAULT_PROFILE = "together-minimax"


class Price(BaseModel):
    """USD per million tokens, with where the number came from."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    input_per_mtok: float = Field(ge=0)
    output_per_mtok: float = Field(ge=0)
    source: str
    as_of: str = Field(pattern=r"^\d{4}-\d{2}-\d{2}$")

    def cost_usd(self, input_tokens: int, output_tokens: int) -> float:
        return (input_tokens * self.input_per_mtok + output_tokens * self.output_per_mtok) / 1_000_000


class ModelProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str = Field(pattern=r"^[a-z0-9]+$")  # also names the key: <PROVIDER>_API_KEY, <provider>-api-key
    base_url: str = Field(pattern=r"^https?://")
    model: str
    model_label: str  # shown in the Aphelion agent
    max_tokens: int = Field(gt=0)
    price: Optional[Price] = None  # omitted until confirmed; evals then report cost as n/a
    note: Optional[str] = None

    @property
    def needs_key(self) -> bool:
        return self.provider != "none"

    def api_key(self, env: Mapping[str, str] = os.environ) -> Optional[str]:
        """The key for this profile's provider, or None if it isn't set (or isn't needed)."""
        if not self.needs_key:
            return "not-needed"
        return env.get(f"{self.provider.upper()}_API_KEY") or env.get("MODEL_API_KEY") or None

    def public(self) -> Dict[str, str]:
        """Safe to show users: which model answers."""
        return {"model": self.model_label}


@lru_cache(maxsize=1)
def load_profiles() -> Dict[str, ModelProfile]:
    import json

    raw = json.loads(PROFILES_PATH.read_text())
    return {name: ModelProfile(**p) for name, p in raw.items()}


def get_profile(name: str) -> ModelProfile:
    profiles = load_profiles()
    if name not in profiles:
        raise KeyError(f"unknown MODEL_PROFILE {name!r}; known: {sorted(profiles)}")
    return profiles[name]


# Fail fast at import if the file is invalid.
load_profiles()
