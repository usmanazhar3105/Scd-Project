# ADR 0001: Multi-Agent Microservice Architecture for Idea Validation

- **Status**: Accepted
- **Deciders**: Idea Validator Core Team
- **Date**: 2026-11-27

---

## Context and Problem Statement

The "idea-validator" system evaluates product ideas across multiple validation axes: market demand, pain point severity, technical feasibility, competitive landscape, and economic viability.

Evaluating an idea requires coordinating specialized tasks:
1. Scouting external signals (web scraping, social discussions, search volume).
2. Knowledge base retrieval and grounding.
3. Domain-specific critique, verification, and scoring against configured rubrics.
4. Synthesizing an overall verdict and recommendation report.

Monolithic architectures make it difficult to independently scale scout tasks (I/O bound), LLM inference tasks (latency bound), and scoring/verdict pipelines. We need a modular, maintainable, and observable monorepo structure.

---

## Decision Drivers

- **Modularity**: Specialized agent roles (Scouts, Analyst, Critic, Ideation, Scorer, Verdict) should be decoupled.
- **Configurability**: Validation rubrics and scoring weights must be externalized from code to support different evaluation presets (`startup`, `portfolio`, `course_project`).
- **Observability**: Every agent step, tool call, and token spend needs to be traced through centralized telemetry (`agentops`).
- **Resilience**: Long-running ingestion and fine-tuning pipelines must run asynchronously via dedicated jobs without blocking interactive user requests.

---

## Considered Options

1. **Monolithic Application**: Single FastAPI backend managing all agents and scoring inline.
2. **Multi-Agent Monorepo with Orchestration**: Decoupled microservices (`gateway`, `orchestrator`, `scouts`, `analyst`, `critic`, `scorer`, `verdict`, `agentops`) sharing schemas, rubrics, and configs within a single repository.
3. **Polyrepo**: Independent Git repositories for each service and agent role.

---

## Decision Outcome

Chosen Option: **Option 2 - Multi-Agent Monorepo with Orchestration**.

### Rationale

- **Single Source of Truth**: Rubrics (`rubrics/`), presets (`config/weights.json`), and database schemas stay unified and versioned alongside code.
- **Independent Scaling & Containerization**: The `docker-compose.yml` provides local orchestration with PostgreSQL and Redis, while `services/` and `jobs/` allow containerized deployment or Kubernetes management (`k8s/`).
- **Role Isolation**:
  - `gateway`: API routing, authentication, and client request ingress.
  - `ui`: Web frontend for idea submission and visual scorecards.
  - `orchestrator`: Workflow state machine coordinating agent executions.
  - `scouts`: Market data scrapers and search integration.
  - `kb`: Vector store and retrieval-augmented grounding.
  - `validators`, `scorer`, `verdict`, `critic`: Deterministic and LLM-based rubric grading.
  - `agentops`: Tracing, metrics, and agent audit trails.

---

## Consequences

### Positive

- Clean separation of concerns between agents, data ingestion jobs, and user-facing APIs.
- Rubrics and scoring presets can be updated without redeploying service binaries.
- Common linting and type safety enforced monorepo-wide using `ruff` and `mypy`.

### Negative / Trade-offs

- Requires robust container orchestration (`docker-compose` locally, `k8s` in production).
- Service-to-service communication requires standardized protocol definitions (REST / gRPC / Redis pub-sub).
