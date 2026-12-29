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


class ModelProfile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    provider: str = Field(pattern=r"^[a-z0-9]+$")  # also names the key: <PROVIDER>_API_KEY, <provider>-api-key
    provider_label: str
    base_url: str = Field(pattern=r"^https?://")
    model: str
    model_label: str
    # Only claim "open-weight" in the UI when the license has been checked.
    open_weight: bool = False
    max_tokens: int = Field(gt=0)
    note: Optional[str] = None

    @property
    def needs_key(self) -> bool:
        return self.provider != "none"

    def api_key(self, env: Mapping[str, str] = os.environ) -> Optional[str]:
        """The key for this profile's provider, or None if it isn't set (or isn't needed)."""
        if not self.needs_key:
            return "not-needed"
        return env.get(f"{self.provider.upper()}_API_KEY") or env.get("MODEL_API_KEY") or None

    def public(self) -> Dict[str, object]:
        """Safe to show users: which model answered, and where it runs."""
        return {"model": self.model_label, "provider": self.provider_label, "open_weight": self.open_weight}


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
