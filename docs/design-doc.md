# Aphelion design doc

_Status: draft_

## Goals
- Give someone a credible, sourced estimate of their annual footprint in under a minute.
- Help them find their biggest levers through a conversational coach whose numbers are always computed, never generated.
- Run on an open-weight model at near-zero idle cost.

## Non-goals
- A complete lifecycle footprint. The scope is home energy, driving, flights and diet, so goods and services are excluded and totals will be lower than national per-capita averages.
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
Emission factors live in `agent/aphelion/calculator/factors.json`, and each one records its source. Home energy is divided by household size. Driving, flights and diet are per person.

## Cost model
TODO: fill in with measured numbers (`docs/cost-and-latency.md`).

## Open questions
- Should the self-hosted model become the default once cold start is measured?
