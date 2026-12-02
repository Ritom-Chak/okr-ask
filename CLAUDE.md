# okr-ask: project context for Claude Code

Dissertation project by Ritom Chakraborty (BITS Pilani, ID 2024AC05297).
Final presentation window: 20 Feb to 5 Mar 2027. Plan phases 1 to 3 are due by mid-January 2027.

## What this project is

Imagine the OKR platform (MyPrism) has NO project health feature, and we build one.
We build an early-warning system for project risk across the OKR hierarchy, then put a
plain-English question layer on top. All data is synthetic, because real data is confidential.

Research questions:
- RQ1: Which signals predict that a project will go wrong within 4 weeks? Compare a simple
  rule, structured-signals-only, comments-only and combined models. Metrics: problems caught
  (recall), false alarms, weeks of warning (lead time), with significance tests.
- RQ2: How should project risk roll up the hierarchy (project to initiative to key result to
  objective)? Plain average vs a hierarchy-aware method.
- RQ3: Can a manager just ask? Compare three approaches for answering plain-English risk
  questions (intent-and-slot, fine-tuned small model, LLM tool calling) by question type:
  accuracy, latency, cost.
RQ1 and RQ2 are the core. RQ3 builds on the existing nlq/ prototype.

## Repo layout

- src/            NestJS app (MyPrism-like API). Do not change unless asked.
- web/            Angular UI for projects and their milestones, deliverables, approvals (calls the API in src/).
- generator/      Python synthetic data generator (MyPrism-shaped rows for MySQL).
- generator/study/ Phase 1 study dataset: hidden-cause simulator, weekly features, baseline. See docs/GENERATOR.md.
- nlq/            Python FastAPI service: plain-English questions via typed read-only tools.
- docker/, docker-compose.yml, Dockerfile  Docker setup (docker-compose.yml is git-ignored).
- docs/PLAN.md    The detailed plan for the generator rebuild. Read it before coding.
- data/           Generated data and logs. Do not commit generated data.

## Working rules

- Read docs/PLAN.md first. Ask before any change that is not covered there.
- Work in small steps. After each step, run the tests and show the result.
- Keep the existing MyPrism-shaped tables and the nlq service working. Do not break them.
- Never invent results. Any number you report must come from a run. Label early results preliminary.
- Do not touch .env or commit secrets. Do not commit generated data.
- Python code: type hints, short docstrings that say why, tests for new behaviour.
- Everything must be reproducible from a seed.
- Plain, simple wording in docs and comments. The author must be able to explain every part.
