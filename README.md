# Aphelion

Estimate your carbon footprint in under a minute, then talk to an AI coach about the changes that would matter most.

1. **Intake:** answer 5 questions or pick one of 3 personas
2. **Estimate:** a deterministic calculator gives annual CO₂e by category, with every emission factor sourced
3. **Coach:** an agent running on an open-weight model suggests changes and quantifies each one with the calculator. The LLM never does the arithmetic.

## Architecture

```
Browser ──> Cloud Run: web (React/Vite)          Intake → Results → Coach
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
| `web/` | React + Vite frontend |
| `model/` | vLLM serving container |
| `infra/` | Terraform |
| `evals/` | Agent eval cases and runner |
| `loadtest/` | k6 scripts |
| `docs/` | Design doc, ADRs, measured cost/latency |

## Development

```sh
cd agent
python3 -m venv .venv && source .venv/bin/activate
pip install -e '.[dev]'
pytest
```

## Docs

- [Design doc](docs/design-doc.md)
- [Architecture decision records](docs/adr/)
