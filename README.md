# Aphelion

Estimate your carbon footprint, then talk to an AI agent about the changes that would matter most.

1. **Intake:** answer 5 questions or pick one of 3 personas
2. **Estimate:** a deterministic calculator gives annual CO₂e by category, with every emission factor sourced
3. **Aphelion:** an agent running on an open-weight model suggests changes and quantifies each one with the calculator. Calculates the energy, emissions, and water used for the current chat.

> aph·​elion (noun) the point farthest from the sun in the path of an orbiting celestial body, such as a planet

## Architecture

```
Browser ──> Cloud Run: web (React/Vite)          Intake → Results → Aphelion agent
        └─> Cloud Run: agent-api (FastAPI)
              POST /estimate   Profile → Estimate (pure calculator, no LLM)
              POST /chat       agent loop + tools (estimate_emissions, simulate_change)
                ├─ ModelClient ──> Cloud Run GPU: vLLM (L4, scale-to-zero)
                │              └─> hosted open-weight model API (OpenAI-compatible fallback)
                └─ OpenTelemetry ──> Cloud Trace / Logging / Monitoring
```

Terraform manages all infrastructure. GitHub Actions deploys through Workload Identity Federation, with no long-lived keys.

## Repo layout

| Path | What |
|---|---|
| `agent/` | FastAPI service, calculator, agent loop, model client |
| `agent/evals/` | Agent eval cases, grader and runner |
| `web/` | React + Vite frontend |
| `infra/` | Terraform |
| `docs/` | Design doc, ADRs |

## Development

```sh
cd agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest

# Run the API. Pick a model from aphelion/model_profiles.json; keys go in .env (see .env.example)
cp .env.example .env   # set MODEL_PROFILE and e.g. TOGETHER_API_KEY
uvicorn aphelion.api:app --reload --port 8080 --env-file .env
```

```sh
# In another terminal: the web app (proxies /api → localhost:8080)
cd web && npm install && npm run dev   # http://localhost:5173
```

| Endpoint | Purpose |
|---|---|
| `GET /questions` | The 5 intake questions and their button options |
| `GET /personas` | The 3 personas, each with an estimate |
| `POST /intake` | `{answers}` → profile, assumptions and estimate |
| `POST /estimate` | `{profile}` → annual kg CO₂e by category |
| `POST /chat` | `{profile, assumptions, messages}` → agent reply and the tool calls it made |
| `GET /healthz` | Liveness check |

## Evals

20 agent questions, each with checks (right tool call, stays on topic, no made-up numbers: every kg/t/% figure must match a calculator result), run against any model profiles:

```sh
cd agent && source .venv/bin/activate && set -a && . ./.env && set +a
python -m evals.run                                  # all profiles with keys, 2 repeats
python -m evals.run --profiles fireworks-nemotron-lightning --cases ev-suburban
```

Calls real model APIs (costs cents), so it isn't run in CI; the grader is unit-tested.

## Docs

- [Design doc](docs/design-doc.md)
- [Architecture decision records](docs/adr/)
