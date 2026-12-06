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
├── k8s/                    # Kubernetes manifests (applied with `kubectl apply -k .`)
├── rubrics/
│   └── *.yaml              # One versioned rubric for each of the six dimensions
├── services/
│   ├── agentops/           # Telemetry, tracing, and agent observability
│   ├── analyst/            # Market synthesis and data analysis agent
│   ├── critic/             # Devil's advocate and vulnerability critic agent
│   ├── gateway/            # API gateway and request ingress
│   ├── ideation/           # Idea expansion and pivot generator
│   ├── kb/                 # Knowledge base and vector retrieval service
│   ├── orchestrator/       # Multi-agent workflow coordination engine
│   ├── scorer/             # Model scoring of one dimension with a rubric
│   ├── scouts/             # Market search and social discussion scouts
│   ├── tools/              # Shared agent tool integrations
│   ├── ui/                 # Web dashboard and report viewer
│   ├── validators/         # Domain-specific validation agents
│   └── verdict/            # Rule engine: gates, weights, thresholds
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

Start the core infrastructure (PostgreSQL on port `5432`, Redis on port `6379`) along with backend services:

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

Weights and thresholds are in [`config/weights.json`](config/weights.json). Rubrics are in [`rubrics/`](rubrics/). All presets use Go at 70, No-Go below 50 and a floor of 1.5.

| Preset | Demand | Competition | Differentiation | Feasibility | Risk | Learning |
|---|---|---|---|---|---|---|
| `startup` | 25 | 20 | 20 | 15 | 15 | 5 |
| `portfolio` | 15 | 15 | 15 | 25 | 10 | 20 |
| `course_project` | 10 | 10 | 15 | 35 | 10 | 20 |

---

## Documentation

- [Runbook](docs/RUNBOOK.md): start, load data, deploy, evaluate, replay.
- [Decision records](docs/decisions/).
- [AI-usage log](docs/AI-USAGE.md).

---

## Continuous Integration & Branch Protection

All contributions targeting the `main` branch must pass the **PR Checks** workflow defined in [`.github/workflows/pr-checks.yml`](.github/workflows/pr-checks.yml).

### Required Status Checks

| Job | What it does |
|---|---|
| `lint-and-type` | `ruff check .`, then `mypy src` for one service at a time |
| `unit-tests` | `pytest` in every service and job |
| `ui-tests` | `npm test` and `npm run build` in `services/ui` |
| `retrieval-gate` | `pytest eval/retrieval`, fails when Recall@5 is below 0.60 |
| `docker-build-and-scan` | Builds 14 images, fails on an unfixed CRITICAL finding (Trivy) |
| `manifest-validation` | `kubeconform -strict` on the rendered kustomization |

### Branch Protection Configuration
In GitHub repository settings under **Settings > Branches > Branch protection rules > `main`**:
- Check **"Require a pull request before merging"** (require at least 1 approval).
- Check **"Require status checks to pass before merging"**:
  - Select `Lint & Type Check` (`lint-and-type`)
  - Select `Unit Tests` (`unit-tests`)
  - Select `UI Component Tests & Build` (`ui-tests`)
  - Select `Retrieval Quality Gate (Recall@5 >= 0.60)` (`retrieval-gate`)
  - Select `Docker Build & Trivy Scan` (`docker-build-and-scan`)
  - Select `Kubernetes Manifest Validation` (`manifest-validation`)
- Check **"Require branches to be up to date before merging"**.
- Check **"Do not allow bypassing the above settings"**.

Web UI: dashboard, validate, discover, history and profile pages.
Web UI: React and Vite app in services/ui.
