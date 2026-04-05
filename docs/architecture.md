# Architecture Documentation

Chinese version: [zh/architecture.zh.md](zh/architecture.zh.md)

## Project Positioning

**Investment Research Copilot** is an agentic AI full-stack project for investment research and data-engineering workflows. Users submit research or analytical tasks in natural language, the backend agent plans a tool-calling chain automatically, risky write operations are routed through a human approval loop, and the system returns structured summaries and charts.

---

## Overall System Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│                        Browser / Frontend UI                        │
│                                                                     │
│  ┌───────────────┐  ┌────────────────┐  ┌──────────────────────┐   │
│  │ Agent Workspace│  │   Run Detail   │  │ Prompt/Knowledge/    │   │
│  │               │  │                │  │   Data Catalog        │   │
│  │ Task input     │  │ Tool Timeline  │  │                      │   │
│  │ Role selection │  │ System Prompt  │  │ Role Prompts         │   │
│  │ Task templates │  │ Knowledge Evi. │  │ Task Templates       │   │
│  │ Approval cards │  │ Final Summary  │  │ Knowledge Docs       │   │
│  │ Ticker charts  │  │ Approval Log   │  │ RAG Search + Table   │   │
│  └───────┬───────┘  └───────┬────────┘  └──────────┬───────────┘   │
│          │  React + TypeScript + Vite + TanStack Query + Recharts   │
└──────────┼──────────────────┼──────────────────────┼───────────────┘
           │   REST API       │                       │
           ▼   (HTTP/JSON)    ▼                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                     FastAPI Backend (Python 3.12)                   │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                    API Route Layer (platform base)           │   │
│  │  /tasks  /runs  /approvals  /prompts  /providers  /data      │   │
│  │  /knowledge  /catalog  /health                                │   │
│  └──────────────────────────┬───────────────────────────────────┘   │
│                             │                                       │
│  ┌──────────────────────────▼───────────────────────────────────┐   │
│  │                    Four Intelligent Layers                   │   │
│  │                                                              │   │
│  │  ┌─────────────────────────────────────────────────────┐    │   │
│  │  │          Agent Orchestration Layer                  │    │   │
│  │  │  AgentOrchestrator                                  │    │   │
│  │  │  • accepts Tasks and loads Prompt Versions          │    │   │
│  │  │  • runs the LLM loop (up to 20 turns)               │    │   │
│  │  │  • parses tool_calls and dispatches to tools        │    │   │
│  │  │  • waits for approvals and resumes with decision    │    │   │
│  │  │    summary messages                                 │    │   │
│  │  │  • persists ToolCalls, AgentRuns, and final summary │    │   │
│  │  └──────────────────────┬──────────────────────────────┘    │   │
│  │                         │                                   │   │
│  │  ┌──────────────────────▼──────────────────────────────┐    │   │
│  │  │          MCP Tool Execution Layer                   │    │   │
│  │  │  TOOL_REGISTRY (22 tools)                           │    │   │
│  │  │                                                     │    │   │
│  │  │  DB discovery  │ DB analysis     │ DB writes        │    │   │
│  │  │  list_tables   │ get_price_stats │ (approval → real │    │   │
│  │  │  get_dataset_  │ check_data_     │ execution)       │    │   │
│  │  │    catalog     │   freshness     │ insert_price_data│    │   │
│  │  │  describe_table│ get_missing_    │ update_price_data│    │   │
│  │  │  list_tickers  │   dates         │ delete_prices    │    │   │
│  │  │  query_db      │ detect_price_   │ backfill_market_ │    │   │
│  │  │                │   anomalies     │   data           │    │   │
│  │  │                │ compare_tickers │                  │    │   │
│  │  │                                                     │    │   │
│  │  │  Platform writes (approval)     │ External read tools│    │   │
│  │  │  write_code                     │ fetch_market_data │    │   │
│  │  │  create_pr                      │ check_github_     │    │   │
│  │  │  trigger_deploy                 │   status          │    │   │
│  │  │                                 │ check_copilot_    │    │   │
│  │  │                                 │   k8s_status      │    │   │
│  │  │                                 │ check_k8s_status  │    │   │
│  │  │                                 │ retrieve_docs     │    │   │
│  │  └──────────────────────┬──────────────────────────────┘    │   │
│  │                         │                                   │   │
│  │  ┌──────────────────────▼──────────────────────────────┐    │   │
│  │  │          Knowledge Layer                            │    │   │
│  │  │  retrieve_knowledge(query, role_profile, scope)     │    │   │
│  │  │  • pgvector cosine-distance top-k retrieval         │    │   │
│  │  │  • filters by role_profile / knowledge_scope        │    │   │
│  │  │  • returns chunk content / score / source document  │    │   │
│  │  │  • embedding: api-proxy-embedding → local fallback  │    │   │
│  │  └──────────────────────┬──────────────────────────────┘    │   │
│  │                         │                                   │   │
│  │  ┌──────────────────────▼──────────────────────────────┐    │   │
│  │  │          Role-based Prompt Layer                    │    │   │
│  │  │  resolve_prompt_for_role(role_profile)              │    │   │
│  │  │  • resolves active PromptVersion by role            │    │   │
│  │  │  • financial_researcher: research analysis and      │    │   │
│  │  │    conclusion synthesis                             │    │   │
│  │  │  • financial_data_engineer: data quality and        │    │   │
│  │  │    pipeline diagnosis                               │    │   │
│  │  │  • binds the actual Prompt Version ID to each run   │    │   │
│  │  └─────────────────────────────────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │  SQLAlchemy Async + asyncpg
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                  PostgreSQL 16 + pgvector                          │
│                                                                     │
│  Stateful business tables         │  Knowledge store                │
│  tasks                            │  knowledge_documents            │
│  agent_runs                       │  knowledge_chunks               │
│  tool_calls                       │   (embedding 1536d)             │
│  approval_requests                │                                 │
│                                   │  Prompt management              │
│  Market data                      │  prompt_templates               │
│  demo_prices                      │  prompt_versions                │
│  dataset_catalog                  │  dataset semantic layer         │
└─────────────────────────────────────────────────────────────────────┘
           │                          │                    │
           ▼                          ▼                    ▼
┌──────────────────┐   ┌─────────────────────┐   ┌──────────────────┐
│   LLM Providers  │   │ External data /     │   │ Embedding        │
│   (via litellm)  │   │ platform services   │   │ Provider         │
│                  │   │                     │   │                  │
│  Gemini 3 Pro    │   │ Yahoo Finance API   │   │ api-proxy-       │
│  Claude Sonnet   │   │ GitHub API          │   │   embedding      │
│  GPT-5           │   │ K8s / Argo CD       │   │ (text-embedding- │
│                  │   │ (via Memex MCP)     │   │  3-small)        │
│  aicanapi.com    │   │                     │   │ ↓ fallback       │
│  proxy forwarding│   │                     │   │ local_hashing-   │
│                  │   │                     │   │ 1536             │
└──────────────────┘   └─────────────────────┘   └──────────────────┘
```

---

## Core Data Flow: Full Lifecycle of an Agent Run

The `Show Detailed Architecture` section on the Home page displays a presentation-oriented sequence diagram. It compresses the real runtime path into five lifelines:

- **Frontend UI**: submits tasks, polls run state, and renders Final Summary, Tool Timeline, and Knowledge Evidence
- **Agent Orchestrator**: loads the active role prompt, drives the LLM tool-calling loop, and handles approval waiting/resume
- **MCP Tool Layer**: dispatches `query_db`, `retrieve_docs`, `get_dataset_catalog`, `check_copilot_k8s_status`, and other tools through `TOOL_REGISTRY`, enforcing read/write policy boundaries
- **Knowledge + Prompt**: handles prompt routing through `resolve_prompt_for_role(...)` and pgvector RAG retrieval through `retrieve_docs(...)`
- **Postgres + K8s**: PostgreSQL/pgvector persists run state, prompts, catalog metadata, and knowledge chunks; local k3s provides read-only runtime state for `check_copilot_k8s_status`

There are two intentional abstractions in the diagram:

- The `Agent Orchestrator` lifeline **combines the FastAPI API router and the background AgentOrchestrator**
  - `01 Create Task + AgentRun` first hits `/tasks` and `/tasks/{id}/run`, then hands off to the background orchestrator
  - `12/13 Poll GET /runs/:id and /tool-calls` also means the UI is polling APIs and receiving run/tool-call data back
- `05/06` and `07/08` are **optional branches**
  - If the LLM selects a DB/K8s/Catalog tool in that turn, the flow goes through `05/06`
  - If it selects `retrieve_docs`, the flow goes through `07/08`
  - In the real agent loop these branches can alternate across turns; they are not a single rigid path that every run must execute

If you narrate the diagram top-to-bottom, the main storyline is:

1. The UI creates a Task and AgentRun, carrying `role_profile`
2. The agent resolves `system_prompt` and `prompt_version_id` through `resolve_prompt_for_role(...)`
3. The agent enters the LLM tool-calling loop and dispatches the next tool through `TOOL_REGISTRY`
4. If the selected tool is DB/Catalog/K8s-oriented, the Tool Layer reads structured state from Postgres or local k3s
5. If the selected tool is knowledge retrieval, the Tool Layer calls `retrieve_docs(...)`, and the Knowledge Layer returns pgvector top-k chunks with sources and scores
6. The Tool Layer returns results to the agent; if a write path is requested, it returns ApprovalRequest / WriteToolError and pauses for a human decision
7. The agent **persists ToolCalls, Approvals, and Prompt Version incrementally** during execution, then writes Final Summary when the run completes
8. The UI polls `/runs/{id}` and `/runs/{id}/tool-calls` and finally displays the Markdown report, charts, knowledge evidence, and approval trail

```
The user submits a task in Workspace
        │
        ▼
POST /tasks → create Task (role_profile, description)
        │
        ▼
POST /tasks/{id}/run → create AgentRun and start AgentOrchestrator asynchronously
        │
        ▼
┌───────────────────────────────────────────────┐
│           AgentOrchestrator._agent_loop       │
│                                               │
│  1. resolve_prompt_for_role → load System Prompt│
│     record prompt_version_id                  │
│                                               │
│  2. litellm.completion(messages, tools=TOOLS) │
│     ↓ LLM returns tool_calls                  │
│                                               │
│  3. For each tool_call:                       │
│     ├─ read tool → call_tool() executes now   │
│     │   persist ToolCall(status=completed)    │
│     └─ write tool → WriteToolError            │
│         create ApprovalRequest(pending)       │
│         persist ToolCall(status=blocked)      │
│         run.status = awaiting_approval        │
│                                               │
│  4. [wait] independent polling loop waits for │
│     approval without consuming LLM turns      │
│                                               │
│  5. User approves/rejects in the UI           │
│     → approvals.py executes real SQL          │
│       (write_db)                              │
│     → ToolCall.status = approved/rejected     │
│     → run.status = running                    │
│                                               │
│  6. Inject approval decision summary message  │
│     and continue LLM execution                │
│                                               │
│  7. finish_reason=stop → _complete_run        │
│     persist final_summary                     │
│     iteration limit exceeded → _fail_run      │
│       (status=failed)                         │
└───────────────────────────────────────────────┘
        │
        ▼
Frontend polls GET /runs/{id} + /runs/{id}/tool-calls
and renders Tool Timeline, Knowledge Evidence,
Final Summary, and charts
```

---

## Approval Gate

```
REQUIRES_APPROVAL = {
    write_code, create_pr, trigger_deploy,   # platform writes
    write_db, modify_pipeline                 # data writes
}

Tool call
    │
    ├─ Is the tool in REQUIRES_APPROVAL?
    │       YES → raise WriteToolError immediately
    │              → ApprovalRequest(pending)
    │       NO  → call_tool()
    │               │
    │               └─ Does execution raise WriteToolError?
    │                       YES → ApprovalRequest(pending)
    │                       NO  → ToolCall(completed)
    │
    └─ run.status = awaiting_approval
            │
            ├─ user approves → execute real SQL
            │                 → ToolCall(approved)
            │                 → run = running
            └─ user rejects  → ToolCall(rejected)
                              → run = running
                    │
                    └─ LLM receives a decision summary
                       and continues the task
```

---

## Tool Inventory (22 tools)

### DB discovery tools (read-only)
| Tool | Function |
|------|----------|
| `list_tables` | Lists all database tables |
| `get_dataset_catalog(table_name)` | Reads shared Data Catalog metadata, field descriptions, freshness, ticker coverage, and sample rows |
| `describe_table(name)` | Returns schema, row count, and sample data |
| `list_tickers` | Returns ticker coverage and date ranges in `demo_prices` |
| `query_db(sql)` | Guardrailed free-form SELECT, capped at 100 rows |

### DB analysis tools (read-only)
| Tool | Function |
|------|----------|
| `get_price_stats(ticker, days)` | avg_return / volatility / max_drawdown / PnL |
| `check_data_freshness(table)` | Latest record time and fresh/stale status |
| `get_missing_dates(ticker, start, end)` | Detects time-series gaps and coverage percentage |
| `detect_price_anomalies(ticker, days, z)` | Return outliers beyond a Z-score threshold |
| `compare_tickers(tickers, days)` | Pearson correlation matrix plus cross-ticker summary stats |

### DB write tools (approval-gated; real SQL runs only after approval)
| Tool | Function |
|------|----------|
| `insert_price_data(ticker, date, close, ...)` | Inserts a single market-data row |
| `update_price_data(ticker, date, close?, returns?, pnl?)` | Corrects an existing row with arbitrary field combinations |
| `delete_prices(ticker, before_date?)` | Deletes historical price records |
| `backfill_market_data(ticker, days)` | Pulls Yahoo Finance data in bulk and writes it into `demo_prices` |

### External tools (read-only)
| Tool | Function |
|------|----------|
| `fetch_market_data(ticker, days)` | Pulls Yahoo Finance daily bars |
| `retrieve_docs(query)` | Runs pgvector RAG retrieval over knowledge documents |
| `check_github_status(repo)` | Reads GitHub PR / CI state |
| `check_copilot_k8s_status()` | Inspects only the local Copilot namespace for pods/services/PVCs/events/backend health; namespace-scoped read-only self-check tool |
| `check_k8s_status(namespace)` | Reads generic Kubernetes pod health |

### Platform write tools (approval-gated)
| Tool | Function |
|------|----------|
| `write_code(file_path, content)` | Writes code files |
| `create_pr(title, body, branch)` | Creates GitHub pull requests |
| `trigger_deploy(app_name, revision)` | Triggers Argo CD deployment |

---

## Technology Stack

| Layer | Technology |
|------|------------|
| **Frontend** | React 18 + TypeScript + Vite + TanStack Query + Recharts + Tailwind CSS |
| **Backend** | Python 3.12 + FastAPI + SQLModel + SQLAlchemy Async + asyncpg |
| **LLM integration** | litellm with switchable Gemini / Claude / GPT providers |
| **Database** | PostgreSQL 16 + pgvector for unified state and vector retrieval |
| **Vector retrieval** | pgvector cosine distance with 1536-dimension embeddings |
| **Containerization** | Docker + Docker Compose |
| **Tooling layer** | Custom Tool Registry with OpenAI function-calling-compatible schema |

---

## Directory Structure

```
investment-research-copilot/
├── backend/
│   └── app/
│       ├── api/routes/          # FastAPI routes (platform base)
│       │   ├── tasks.py
│       │   ├── runs.py
│       │   ├── approvals.py     # approval gate + run resume logic
│       │   ├── prompts.py
│       │   ├── providers.py
│       │   ├── catalog.py
│       │   ├── knowledge.py
│       │   └── data.py
│       ├── agent/               # Agent Orchestration Layer
│       │   └── agent_orchestrator.py
│       ├── tools/               # MCP Tool Execution Layer
│       │   ├── mcp_client.py    # TOOL_REGISTRY + call_tool
│       │   ├── db_tool.py       # implementation of 11 DB tools
│       │   └── write_tool_error.py
│       ├── knowledge/           # Knowledge Layer
│       │   └── retrieval.py
│       ├── prompts/             # Role-based Prompt Layer
│       │   └── role_profiles.py
│       ├── models/              # SQLModel ORM models
│       ├── db/                  # DB connection + migrations
│       ├── core/                # config
│       └── services/            # thin shim / re-export layer
│           ├── catalog_service.py
│           ├── llm_provider.py  # TOOLS schema + litellm wrapper
│           └── mcp_client.py
├── frontend/
│   └── src/
│       ├── pages/
│       │   ├── AgentWorkspace.tsx
│       │   ├── DataCatalog.tsx
│       │   ├── RunDetail.tsx
│       │   ├── PromptRegistry.tsx
│       │   └── KnowledgeDocs.tsx
│       ├── components/
│       │   ├── ToolTimeline.tsx
│       │   ├── ApprovalCard.tsx
│       │   ├── PriceChart.tsx
│       │   └── StatusBadge.tsx
│       └── api/client.ts
├── docs/
│   ├── architecture.md          # this document
│   ├── jd-mapping.md
│   └── roadmap.md
└── docker-compose.yml
```
