# Investment Research Copilot Roadmap

## Summary

Build a full-stack **Investment Research / Analytics Copilot** that combines:

- the business narrative and workflows of an investment research assistant
- the platform automation capabilities of an AI Ops copilot
- the data-pipeline and analytics capabilities of a data agent

The system should use **FastAPI + React + PostgreSQL** as the product layer, reuse **Memex** as the MCP / knowledge / ops tool layer, manage prompts through a **versioned Prompt Registry**, and run first on **local Docker + a lightweight K8s/Argo CD demo environment**.

The core demo flow is:

**Docs/SOP retrieval -> planning -> controlled tool execution -> PR/CI/CD -> deployment/status checks -> data query/pipeline update -> visualization + final summary**

High-risk actions must require **human approval**, especially code writes, PR creation, deployment triggers, and business-data mutations.

## Product Scope

### Business Direction

The project should be framed as an **Investment Research Copilot for market data, strategy analytics, and research pipeline operations**.

This keeps the product aligned with asset-management-oriented AI Engineer roles while still leveraging engineering platform and data infrastructure skills.

### What the Copilot Should Do

- Understand a research or analytics task described in natural language
- Retrieve task-specific context from docs, SOPs, schema references, and runbooks
- Produce an execution plan before calling tools
- Query databases and inspect data assets
- Propose or generate pipeline / SQL / code changes
- Create PRs only after user approval
- Check GitHub Actions / CI status
- Inspect deployment and runtime state through Argo CD, Kubernetes, and Grafana-related tools
- Produce user-facing analytics outputs, summaries, and charts
- Record prompt versions, retrieved context, tool traces, approvals, and final outputs

## Architecture Plan

### 1. Frontend: Agent Workspace

The frontend should be a portfolio-friendly **Agent Workspace** instead of a plain chat page.

### Core Pages

- **Agent Workspace**
  - task input
  - generated execution plan
  - tool-call timeline
  - approval cards
  - final result and charts

- **Run Detail**
  - full prompt/tool trace
  - retrieved context
  - execution status transitions
  - approval decisions
  - linked PR / deployment / chart outputs

- **Prompt Registry**
  - prompt templates
  - versions
  - task type mapping
  - active/inactive status
  - run history per version

- **Data / Pipeline Catalog**
  - tracked datasets/tables
  - pipeline metadata
  - schema and freshness info
  - generated SQL and chart references

- **Ops Status**
  - CI/CD state
  - Argo CD app status
  - K8s workload health
  - key logs/metrics summaries

### 2. Backend: FastAPI Orchestration Layer

The backend should own:

- user requests / task creation
- agent run orchestration
- tool routing into MCP/Memex
- prompt rendering and prompt-version selection
- approval state handling
- run persistence and audit logs
- data/pipeline metadata APIs
- result aggregation for frontend rendering

### Core Domain Objects

- `Task`
- `AgentRun`
- `ToolCall`
- `ApprovalRequest`
- `PromptTemplate`
- `PromptVersion`
- `DatasetMetadata`
- `PipelineMetadata`

### Default Approval Policy

- Read-only docs/context lookup: auto-allowed
- Read-only platform/data inspection: auto-allowed
- Code generation proposal: auto-allowed
- Writing code to a branch: approval required
- Creating PRs: approval required
- Triggering deployment/sync actions: approval required
- Writing business data or modifying production-like tables: approval required

### 3. Database: PostgreSQL

PostgreSQL should store both product state and metadata:

- tasks and agent runs
- tool-call traces and statuses
- approval requests and decisions
- prompt templates and prompt versions
- linked retrieved context references
- dataset and pipeline metadata
- generated analysis artifacts metadata

For MVP, PostgreSQL is sufficient as the primary database. Vector search / embedding-based retrieval can be added later if needed.

### 4. MCP / Memex Tool Layer

Memex should be reused as the lower-level MCP and knowledge layer instead of rebuilding everything from scratch.

### Initial Tool Categories

- **Docs / Context tools**
  - retrieve SOPs
  - retrieve project/domain docs
  - inspect workspace context

- **GitHub / CI tools**
  - inspect repo state
  - inspect PRs
  - inspect GitHub Actions status/logs
  - create PRs after approval

- **Platform Ops tools**
  - inspect Argo CD app status
  - inspect K8s resources, logs, and events
  - inspect service/host/container state where relevant

- **Data tools**
  - inspect table schema
  - run read-only SQL queries
  - write controlled pipeline metadata or staging outputs after approval

- **Monitoring tools**
  - retrieve metrics or dashboard-relevant summaries from Grafana-compatible sources

### 5. Prompt Registry and Agent Workflow

Prompt management should be a first-class feature, not hardcoded strings only.

### Prompt Registry Requirements

- Store prompt templates and versions
- Associate prompt versions with task types / workflow stages
- Mark one version as active per task type
- Link each agent run to the prompt version used
- Persist rendered prompt inputs, retrieved context references, and output summaries

### Agent Workflow Shape

For V1, a structured single-agent workflow is enough if it has explicit stages:

1. understand task
2. retrieve context
3. generate plan
4. execute approved read actions
5. propose write/deploy actions
6. wait for approval
7. continue execution
8. verify CI/deployment/data output
9. produce final summary

For V2/V3, this can evolve into a **Planner + Executor + Reviewer/Verifier** pattern.

## Roadmap by Phase

## V1: Research-to-Deploy MVP

### Goal

Deliver one end-to-end demo where a user submits a research/data task and the agent can use docs, database, GitHub, CI/CD, and deployment-status tools to complete a controlled workflow with human approval.

### V1 Scope

- Build React Agent Workspace with:
  - task input
  - plan display
  - tool-call timeline
  - approval UI
  - final summary and a simple chart/result section

- Build FastAPI backend with:
  - task/run APIs
  - tool-call recording
  - approval handling
  - prompt registry CRUD
  - result APIs for frontend

- Build PostgreSQL schema for:
  - tasks
  - agent runs
  - tool calls
  - approvals
  - prompt templates/versions
  - basic dataset/pipeline metadata

- Integrate Memex/MCP for:
  - docs/SOP retrieval
  - GitHub / GitHub Actions status
  - Argo CD / K8s read-only status
  - Postgres read-only queries

- Define one financial demo scenario:
  - daily price / return / PnL / factor-style pipeline
  - SQL-based data inspection
  - one generated chart or dashboard-like result
  - PR + CI + deployment status inspection as part of the workflow

### V1 Acceptance Criteria

- A user can submit a task from the frontend and see a generated execution plan
- The backend records all tool calls and run states
- Docs/SOP retrieval works through Memex/MCP
- At least one database query is executed and rendered in the final output
- At least one GitHub/CI or Argo CD/K8s status check appears in the run trace
- A write/deploy action is blocked until human approval is granted
- Prompt version used by the run is stored and visible

## V2: Deeper Data and Ops Automation

### Goal

Expand from a narrow MVP demo into a stronger platform that can reason over data assets, pipeline metadata, and platform status with better workflow structure.

### V2 Scope

- Add dataset/table and pipeline catalog pages
- Add schema introspection and richer metadata tracking
- Add data quality checks and freshness checks
- Add controlled writes to staging tables or generated pipeline configs
- Add richer Argo CD / K8s / Grafana status aggregation and incident summaries
- Add failure diagnosis and rollback suggestions
- Upgrade agent orchestration to multi-stage Planner / Executor / Reviewer
- Add RAG over docs, schema docs, SOPs, and runbooks instead of only direct file retrieval
- Improve frontend run visualization and linked artifacts

### V2 Acceptance Criteria

- Users can inspect datasets, schema, and pipeline metadata in the UI
- The agent can diagnose at least one CI/deployment/runtime failure scenario using ops tools and docs
- The agent can generate or update a controlled pipeline artifact with approval
- RAG-based context retrieval improves task grounding beyond fixed document lookup

## V3: Portfolio-Grade LLMOps, Evaluation, and Governance

### Goal

Turn the project into a portfolio-grade AI engineering system with stronger observability, prompt evaluation, governance, and polished demo narratives.

### V3 Scope

- Prompt and agent observability:
  - prompt version used
  - retrieved context
  - tool traces
  - latency and error categories
  - approval audit trail

- Prompt evaluation:
  - curated benchmark tasks
  - offline replay / regression comparison
  - prompt version comparison
  - success/failure labeling

- Governance and safety:
  - RBAC or role-based action scopes
  - dangerous-tool classification
  - mandatory approval for write/deploy/prod-like actions
  - audit logs
  - no secrets stored in repo

- Portfolio packaging:
  - architecture diagram
  - system design doc
  - demo scripts
  - JD mapping doc
  - resume-ready project bullets

### V3 Acceptance Criteria

- Runs are replayable and auditable
- Prompt versions can be compared on a fixed task set
- Human approval and tool-safety rules are clearly enforced and documented
- The project has a polished demo flow and documentation suitable for job applications

## Non-Goals for the First Phase

- Do not start with full cloud production deployment
- Do not build a generic all-purpose agent platform without a financial research narrative
- Do not implement heavy fine-tuning or embedding/reranker experiments before the core product workflow works
- Do not let autonomous write/deploy actions bypass human approval in MVP

## Implementation Notes

- Keep the first version small enough to demo, but architect it so each V2/V3 capability extends a real subsystem instead of being a rewrite.
- Prefer one strong end-to-end demo scenario over many shallow tool integrations.
- Reuse existing Memex ideas and components wherever practical, but keep this repo as the product-facing application layer.
- Optimize the project narrative for AI Engineer interviews: full-stack GenAI, MCP/Agent orchestration, RAG, LLMOps, data engineering, and cloud-native operations.
