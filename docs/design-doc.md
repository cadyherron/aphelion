# Aphelion design doc

_Status: draft_

## Goals
- Give the user a credible, sourced estimate of their annual footprint in under a minute.
- Help them find their biggest levers through a conversational coach whose numbers are always computed, never generated.
- Run on an open-weight model at near-zero idle cost.

## Non-goals
- A complete lifecycle footprint. The scope is home energy, driving, flights and diet. Goods and services are excluded and totals will be lower than national per-capita averages.
- Accounts or saved sessions (v1 is stateless).

## System overview
See the diagram in the [README](../README.md).

## Key decisions
| # | Decision | ADR |
|---|---|---|
| 1 | Cloud Run GPU (scale-to-zero) over an always-on Vertex endpoint | TODO |
| 2 | vLLM with an OpenAI-compatible API; hosted fallback behind the same client | TODO |
| 3 | Small instruction-tuned open model with tool calling | TODO |
| 4 | Calculator does all arithmetic; the agent must call tools for numbers | TODO |
| 5 | Stateless API; client holds profile + conversation | TODO |
| 6 | Cost guardrails: max instances, rate limits, turn cap, budget alerts | TODO |

## Calculator
All numbers live in `agent/aphelion/calculator/data/`, split by kind:

| File | Contents |
|---|---|
| `emission_factors.json` | Published science: state grid intensity, fuels, vehicles, flights, diet |
| `assumptions.json` | Product decisions: what "Small house" or "Not sure" means, US-average inputs |
| `inference.json` | Footprint of the coach's own model calls |
| `sources.json` | Bibliography; every factor cites one of these by id |

Every number has the same shape: value, unit, confidence (`published`, `derived` or `estimate`), source and an optional note. `factors.py` loads and validates everything at startup (units, sources, coverage of every option), so bad data fails fast. Home energy is divided by household size; driving, flights and diet are per person. Values are kept at full precision and rounded only for display.

## Cost model
TODO: fill in with measured numbers (`docs/cost-and-latency.md`).

## Open questions
- Should the self-hosted model become the default once cold start is measured?
