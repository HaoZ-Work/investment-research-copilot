# Investment Research Copilot

Chinese version: [docs/zh/README.zh.md](docs/zh/README.zh.md)

Investment Research Copilot is a portfolio-grade full-stack Agentic AI application built to demonstrate practical AI engineering skills across:

- end-to-end GenAI product development
- agent orchestration and tool calling
- RAG and knowledge grounding
- prompt governance and evaluation
- controlled data operations and approval workflows
- testing, Docker, and Kubernetes-based runtime validation

The project uses a single-agent architecture with role-based prompts, a shared tool policy, auditable tool traces, and a lightweight but complete product surface for research, data engineering, and infrastructure self-check scenarios.

## Positioning

This repository is not meant to replicate an internal enterprise platform one-to-one. It is designed as a proof project that shows I can:

- turn an AI product idea into a working application
- connect frontend, backend, database, LLM, tools, and deployment into one coherent system
- build practical guardrails, auditability, and evaluation loops around an AI agent

## Demo Scenarios

### 1. Financial Researcher

- retrieve research SOPs and domain knowledge from the internal knowledge base
- query market data and compute return/performance metrics
- produce a Markdown investment memo with supporting charts and cited sources

### 2. Financial Data Engineer

- inspect dataset schema, freshness, coverage, and data-quality signals
- use the shared Data Catalog semantic layer before querying raw tables
- request controlled write operations such as backfills or targeted fixes through approval gates

### 3. Copilot Self-Check

- use the tool layer to inspect the Copilot's own local k3s namespace
- validate pod, service, PVC, event, and backend health status
- generate an incident-style Markdown health report

## What This Project Demonstrates

### Agent orchestration

- single-agent loop with role-based prompt routing
- structured tool calling via a centralized tool registry
- approval blocking and resume flow for risky operations

### RAG and knowledge grounding

- built-in Markdown knowledge workspace
- pgvector-backed retrieval with source metadata
- explicit Knowledge Evidence in the UI

### Controlled tool execution

- read tools run immediately
- write tools trigger ApprovalRequest objects and require human review
- tool calls and approvals are persisted for auditability

### Data application design

- research workspace, run detail page, data catalog, prompt registry, and knowledge docs
- chart rendering, Markdown summaries, and timeline-style execution traces

### Engineering quality

- backend pytest coverage for agent loop, approvals, RAG retrieval, DB guardrails, and controlled writes
- frontend Vitest coverage for component logic
- Playwright E2E coverage for Workspace, Approval, Knowledge Docs, and Data Catalog flows
- Docker Compose runtime and local k3s deployment demo

## Current Product Surface

- **Home Page**
  - product overview, capability summary, architecture flow, and sequence diagram

- **Agent Workspace**
  - create tasks
  - choose a role profile: `financial_researcher` or `financial_data_engineer`
  - launch agent runs and preview final results
  - review pending approvals and recent tasks

- **Run Detail**
  - run state, timing, user prompt, rendered system prompt, tool timeline, approval state, knowledge evidence, and final summary

- **Prompt Registry**
  - role prompts and task templates
  - version creation, activation, and run-time prompt binding

- **Knowledge Docs**
  - Markdown knowledge authoring, publishing, reindexing, and retrieval testing

- **Data Catalog**
  - schema, field descriptions, freshness, row counts, ticker coverage, sample rows, and data quality summary
  - one-click handoff into a Data Engineer task

## Core Capabilities

### Tooling

The system exposes 22 tools across:

- database exploration
- database analytics
- controlled database writes
- market data retrieval
- documentation retrieval
- GitHub and Kubernetes checks
- platform write actions gated by approval

Examples:

- `query_db(sql)` with SELECT-only enforcement, table allowlist, blocked keyword checks, and audit scope markers
- `get_dataset_catalog(table_name)` to expose shared semantic metadata to both users and the agent
- `retrieve_docs(query)` for pgvector-backed knowledge retrieval
- `check_copilot_k8s_status()` for namespace-scoped local k3s self-checks

### Data and storage

- PostgreSQL stores tasks, runs, tool calls, approvals, prompts, knowledge documents, knowledge chunks, evaluation records, and demo price data
- `demo_prices` is populated from real Yahoo Finance daily data for MSFT, AAPL, and GOOGL
- knowledge documents are chunked and indexed for retrieval

### Prompt and evaluation

- role-based prompt routing with persistent prompt versions
- reusable task templates for both roles
- prompt evaluation benchmark support with fixed benchmark tasks and version comparison

## Tech Stack

- **Frontend:** React, TypeScript, Vite, TanStack Query, Recharts, Tailwind CSS
- **Backend:** FastAPI, SQLModel, SQLAlchemy Async, PostgreSQL, litellm
- **Vector retrieval:** pgvector
- **Tool layer:** custom tool registry with MCP-style integration boundaries
- **Deployment:** Docker Compose and local k3s demo manifests

## Architecture

The backend is organized into a platform base plus four intelligent layers:

- `backend/app/api`, `backend/app/db`, `backend/app/models`, `backend/app/core`
- `backend/app/agent`
- `backend/app/tools`
- `backend/app/knowledge`
- `backend/app/prompts`

See:

- [docs/architecture.md](docs/architecture.md)

## Local Development

### Backend

```bash
cd backend
POETRY_VIRTUALENVS_IN_PROJECT=true poetry install --no-root
POETRY_VIRTUALENVS_IN_PROJECT=true poetry run uvicorn app.main:app --host 127.0.0.1 --port 8010
```

### Frontend

```bash
cd frontend
npm install
VITE_API_URL=http://127.0.0.1:8010 npm run dev -- --host 127.0.0.1 --port 3001
```

Open:

- Frontend: `http://127.0.0.1:3001`
- Backend health: `http://127.0.0.1:8010/health`

### Playwright E2E

```bash
cd frontend
npm run test:e2e
```

The E2E suite uses an internal deterministic `e2e-mock` provider so that UI and approval flows can be tested without depending on nondeterministic LLM outputs.

### Docker Compose

```bash
cd /path/to/investment-research-copilot
docker-compose up -d --build
```

By default:

- Frontend: `http://127.0.0.1:3001`
- Backend: `http://127.0.0.1:8010`
- PostgreSQL: `127.0.0.1:5433`

You can switch to a Tailscale or LAN address by changing `TAILSCALE_HOST_IP` in `.env`.

### Local k3s demo

The repository also includes `deploy/k8s/` manifests and a release script for running the Copilot in a local k3s namespace. This exists to demonstrate controlled runtime tool integration, not to claim production cloud parity.

See:

- [deploy/k8s/README.md](deploy/k8s/README.md)

## Public Documentation

- [docs/architecture.md](docs/architecture.md) — architecture, execution flow, tool system, and directory structure
- [docs/zh/README.zh.md](docs/zh/README.zh.md) — Chinese version of the public README
- [docs/zh/architecture.zh.md](docs/zh/architecture.zh.md) — Chinese version of the public architecture document

## Known Limitations

- `check_k8s_status` still falls back to mock behavior when Memex MCP is not configured
- `check_github_status` returns mock output when `GITHUB_TOKEN` is not configured
- `check_copilot_k8s_status` is intentionally scoped to the local demo namespace
- `fetch_market_data` is read-only; persistent writes should go through `backfill_market_data` and the approval path
- the run detail view is still execution-centric and does not yet provide a full chat transcript replay
