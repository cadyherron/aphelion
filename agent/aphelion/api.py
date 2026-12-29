"""HTTP API. Stateless: the client sends the profile and conversation on every request."""

import logging
from functools import lru_cache
from typing import Any, Dict, List, Literal

from fastapi import Depends, FastAPI, HTTPException, Request
from fastapi.exception_handlers import request_validation_exception_handler
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field, field_validator

from .agent_loop import run_agent
from .calculator import (
    PERSONAS,
    QUESTIONS,
    Profile,
    estimate,
    inference_footprint,
    profile_from_answers,
    profile_from_dict,
    us_average,
)
from .config import get_settings
from .model_client import ModelClient, ModelError, ModelUnavailable, OpenAICompatibleClient
from .model_profiles import get_profile
from .ratelimit import RateLimiter, client_ip

MAX_TURNS = 20  # user + assistant messages per conversation
MAX_MESSAGE_CHARS = 2000

log = logging.getLogger("aphelion.api")

app = FastAPI(title="Aphelion API", version="0.1.0")


@app.exception_handler(RequestValidationError)
async def log_validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    # Log where validation failed (never the request body, which may contain user text).
    log.warning("422 on %s: %s", request.url.path, [(e["loc"], e["msg"]) for e in exc.errors()])
    return await request_validation_exception_handler(request, exc)


app.add_middleware(
    CORSMiddleware,
    allow_origins=get_settings().allowed_origins,
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)


# ---------- schemas ----------


class IntakeRequest(BaseModel):
    answers: Dict[str, str] = Field(default_factory=dict)


class EstimateRequest(BaseModel):
    profile: Dict[str, Any]


class ChatMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=MAX_MESSAGE_CHARS)


class ChatRequest(BaseModel):
    profile: Dict[str, Any]
    assumptions: List[Dict[str, str]] = Field(default_factory=list)
    messages: List[ChatMessage] = Field(min_length=1, max_length=MAX_TURNS)

    @field_validator("messages")
    @classmethod
    def last_is_user(cls, v: List[ChatMessage]) -> List[ChatMessage]:
        if v[-1].role != "user":
            raise ValueError("last message must be from the user")
        return v


# ---------- helpers ----------


def _profile(data: Dict[str, Any]) -> Profile:
    try:
        return profile_from_dict(data)
    except (ValueError, TypeError) as e:
        raise HTTPException(status_code=422, detail=str(e))


@lru_cache(maxsize=1)
def _default_client() -> ModelClient:
    return OpenAICompatibleClient(get_settings())


def get_model_client() -> ModelClient:
    try:
        return _default_client()
    except ModelError as e:
        raise HTTPException(status_code=503, detail=f"model not configured: {e}")


@lru_cache(maxsize=1)
def get_rate_limiter() -> RateLimiter:
    s = get_settings()
    return RateLimiter(per_ip_per_minute=s.chats_per_ip_per_minute, daily_limit=s.daily_chat_limit)


# User-facing messages (shown as-is by the web app).
MSG_PER_IP = "You're sending messages quickly. Please wait a minute and try again."
MSG_DAILY = "The coach has reached its daily limit. Please come back tomorrow."
MSG_UNAVAILABLE = "The coach is resting right now. Please try again later."


# ---------- routes ----------


@app.get("/healthz")
def healthz() -> Dict[str, str]:
    return {"status": "ok"}


@app.get("/model")
def model() -> Dict[str, object]:
    """Which model answers in the coach (shown in the UI). Public labels only, no endpoint or key."""
    try:
        return get_profile(get_settings().model_profile).public()
    except KeyError as e:
        raise HTTPException(status_code=503, detail=f"model not configured: {e.args[0]}")


@app.get("/questions")
def questions() -> List[Dict[str, Any]]:
    return QUESTIONS


@app.get("/personas")
def personas() -> List[Dict[str, Any]]:
    return [
        {
            "id": pid,
            "label": p["label"],
            "blurb": p["blurb"],
            "answers": p["answers"],  # lets the UI pre-fill the questions ("Refine my answers")
            "profile": p["profile"].to_dict(),
            "estimate": estimate(p["profile"]).to_dict(),
        }
        for pid, p in PERSONAS.items()
    ]


@app.get("/benchmark")
def benchmark() -> Dict[str, Any]:
    """Average American footprint for the same categories Aphelion covers."""
    return {"label": "Average American", "estimate": us_average().to_dict()}


@app.post("/intake")
def intake(req: IntakeRequest) -> Dict[str, Any]:
    try:
        result = profile_from_answers(req.answers)
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return {**result.to_dict(), "estimate": estimate(result.profile).to_dict()}


@app.post("/estimate")
def estimate_route(req: EstimateRequest) -> Dict[str, Any]:
    return estimate(_profile(req.profile)).to_dict()


@app.post("/chat")
def chat(
    req: ChatRequest,
    request: Request,
    client: ModelClient = Depends(get_model_client),
    limiter: RateLimiter = Depends(get_rate_limiter),
) -> Dict[str, Any]:
    profile = _profile(req.profile)  # validate before counting against limits

    ip = client_ip(request.headers.get("x-forwarded-for"), request.client.host if request.client else None)
    rejection = limiter.check(ip)
    if rejection:
        log.warning("chat rate-limited (%s), retry in %ss", rejection.reason, rejection.retry_after_s)
        raise HTTPException(
            status_code=429,
            detail=MSG_DAILY if rejection.reason == "daily" else MSG_PER_IP,
            headers={"Retry-After": str(rejection.retry_after_s)},
        )

    history = [m.model_dump() for m in req.messages]
    try:
        result = run_agent(client, profile, req.assumptions, history)
    except ModelUnavailable:
        raise HTTPException(status_code=503, detail=MSG_UNAVAILABLE)
    except ModelError as e:
        raise HTTPException(status_code=502, detail=str(e))
    return {
        "reply": result.reply,
        "tool_calls": result.tool_calls,
        # This turn's cost of running the coach itself; the client sums turns for the whole chat.
        "footprint": inference_footprint(result.output_tokens),
    }
