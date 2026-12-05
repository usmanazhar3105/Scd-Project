# Idea Validator

A modular multi-agent platform for automated product idea validation, market demand scoring, and venture feasibility assessment.

---

## Repository Structure

```
idea-validator/
├── .github/
│   └── workflows/          # CI/CD pipelines
├── config/
│   └── weights.json        # Evaluation presets (startup, portfolio, course_project)
├── docs/
│   └── decisions/          # Architecture Decision Records (ADRs)
├── eval/                   # Benchmark datasets and evaluation harnesses
├── jobs/
│   ├── ingestion/          # Data scraping and source ingestion pipelines
│   ├── finetune/           # Model fine-tuning and adaptation scripts
│   └── evaluation/         # Batch offline evaluation jobs
├── k8s/                    # Kubernetes manifests and Helm charts
├── rubrics/
│   └── demand_pain.yaml    # Demand & pain point evaluation rubric definition
├── services/
│   ├── agentops/           # Telemetry, tracing, and agent observability
│   ├── analyst/            # Market synthesis and data analysis agent
│   ├── critic/             # Devil's advocate and vulnerability critic agent
│   ├── gateway/            # API gateway and request ingress
│   ├── ideation/           # Idea expansion and pivot generator
│   ├── kb/                 # Knowledge base and vector retrieval service
│   ├── orchestrator/       # Multi-agent workflow coordination engine
│   ├── scorer/             # Deterministic rubric weight calculator
│   ├── scouts/             # Market search and social discussion scouts
│   ├── tools/              # Shared agent tool integrations
│   ├── ui/                 # Web dashboard and report viewer
│   ├── validators/         # Domain-specific validation agents
│   └── verdict/            # Final recommendation and report generation
├── .env.example            # Environment variables template
├── .gitignore              # Git ignore rules (Python, Node, Docker, secrets)
├── docker-compose.yml      # Local development stack (Postgres, Redis, services)
├── pyproject.toml          # Monorepo Python configuration (ruff, mypy)
└── README.md               # Project documentation and quickstart guide
```

---

## Quickstart Instructions

### Prerequisites

- **Python**: 3.11+
- **Docker & Docker Compose**: v2.20+
- **Node.js**: v20+ (for `services/ui`)
- **Git**

---

### 1. Clone & Setup Environment

```bash
# Clone the repository
git clone <repo-url> idea-validator
cd idea-validator

# Copy environment configuration
cp .env.example .env
```

Edit `.env` to configure your API keys (LLM providers, search APIs, and database credentials).

---

### 2. Python Environment & Tooling

```bash
# Create virtual environment
python -m venv .venv

# Activate virtual environment
# Windows:
.venv\Scripts\Activate.ps1
# Linux / macOS:
source .venv/bin/activate

# Install dependencies with dev tooling
pip install -e ".[dev]"
```

Run code formatting and type checks:

```bash
# Run Ruff linter and formatter
ruff check .
ruff format --check .

# Run Mypy static type checker
cd services/gateway && mypy src --config-file ../../pyproject.toml   # one service at a time
```

---

### 3. Launch Infrastructure & Services

Start the core infrastructure (PostgreSQL on port `5432`, Redis on port `6379`) along with backend placeholder services:

```bash
docker-compose up -d postgres redis
```

Check health status:

```bash
docker-compose ps
```

To run the entire local stack:

```bash
docker-compose up --build
```

---

## Presets & Configuration

Idea scoring weights and rubrics can be adjusted without code changes:

- **Presets** are configured in [`config/weights.json`](file:///d:/uni%20projects%20sem%205/scd%20project/config/weights.json):
  - `startup`: Focuses on pain urgency, market size, and willingness to pay.
  - `portfolio`: Focuses on technical complexity and showcase value.
  - `course_project`: Focuses on academic rubric compliance and feasibility.
- **Rubrics** are defined in [`rubrics/`](file:///d:/uni%20projects%20sem%205/scd%20project/rubrics/):
  - [`demand_pain.yaml`](file:///d:/uni%20projects%20sem%205/scd%20project/rubrics/demand_pain.yaml): Criteria, levels (1-5), weights, and required evidence.

---

## Documentation

- Architecture decisions are tracked as ADRs in [`docs/decisions/`](file:///d:/uni%20projects%20sem%205/scd%20project/docs/decisions/).
- See [`docs/decisions/0001-multi-agent-validation-architecture.md`](file:///d:/uni%20projects%20sem%205/scd%20project/docs/decisions/0001-multi-agent-validation-architecture.md) for the initial architectural design.

---

## Continuous Integration & Branch Protection

All contributions targeting the `main` branch must pass the **PR Checks** workflow defined in [`.github/workflows/pr-checks.yml`](file:///d:/uni%20projects%20sem%205/scd%20project/.github/workflows/pr-checks.yml).

### Required Status Checks
Branch protection on `main` must require the following 5 jobs to succeed prior to merging:

1. **`lint-and-type`**:
   - Python 3.12 environment
   - Enforces formatting & linting with `ruff check .`
   - Static type analysis across all services with `mypy src`, one service at a time

2. **`unit-tests`**:
   - Executes deterministic unit tests for critical decision engines:
     - `pytest services/verdict -q`
     - `pytest services/critic -q`

3. **`retrieval-gate`**:
   - Spawns GitHub Actions service containers for PostgreSQL (with `pgvector`) and Redis
   - Seeds 20 hand-crafted benchmark queries against test card fixtures
   - Evaluates retrieval precision with `pytest eval/retrieval -q`
   - **Quality Gate:** Fails if Recall@5 is strictly less than **0.60** (60%)

4. **`docker-build-and-scan`**:
   - Matrix build across all 13 microservices: `gateway`, `ui`, `orchestrator`, `scouts`, `tools`, `kb`, `analyst`, `ideation`, `validators`, `scorer`, `verdict`, `critic`, and `agentops`
   - Scans generated images with [Trivy](https://github.com/aquasecurity/trivy)
   - **Security Gate:** Fails immediately on any unfixed **CRITICAL** severity vulnerabilities

5. **`manifest-validation`**:
   - Validates all Kubernetes deployment configurations using client-side dry-run:
     - `kubeconform -strict -summary k8s/` (offline schema check)

### Branch Protection Configuration
In GitHub repository settings under **Settings > Branches > Branch protection rules > `main`**:
- Check **"Require a pull request before merging"** (require at least 1 approval).
- Check **"Require status checks to pass before merging"**:
  - Select `Lint & Type Check` (`lint-and-type`)
  - Select `Unit Tests (Verdict & Critic)` (`unit-tests`)
  - Select `Retrieval Quality Gate (Recall@5 >= 0.60)` (`retrieval-gate`)
  - Select `Docker Build & Trivy Scan` (`docker-build-and-scan`)
  - Select `Kubernetes Manifest Validation` (`manifest-validation`)
- Check **"Require branches to be up to date before merging"**.
- Check **"Do not allow bypassing the above settings"**.

Web UI: dashboard, validate, discover, history and profile pages.
Web UI: React and Vite app in services/ui.
