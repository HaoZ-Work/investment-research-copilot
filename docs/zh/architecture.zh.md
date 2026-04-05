# 系统架构文档

English version: [../architecture.md](../architecture.md)

## 项目定位

**Investment Research Copilot** 是一个面向投资研究和数据工程场景的 Agentic AI 全栈项目。用户通过自然语言提交研究或数据分析任务，后端 Agent 自动规划工具调用链路，高风险写操作进入人工审批闭环，最终输出结构化分析报告和图表。

---

## 系统整体架构

```
┌─────────────────────────────────────────────────────────────────────┐
│                         用户浏览器 / 前端                             │
│                                                                     │
│  ┌───────────────┐  ┌────────────────┐  ┌──────────────────────┐   │
│  │ Agent Workspace│  │   Run Detail   │  │ Prompt/Knowledge/    │   │
│  │               │  │                │  │   Data Catalog        │   │
│  │ 任务输入       │  │ Tool Timeline  │  │                      │   │
│  │ 角色选择       │  │ System Prompt  │  │ Role Prompts         │   │
│  │ 任务模板快捷键 │  │ Knowledge Evi. │  │ Task Templates       │   │
│  │ 审批卡片       │  │ Final Summary  │  │ Knowledge Docs       │   │
│  │ Ticker 图表   │  │ Approval Log   │  │ RAG Search + Table   │   │
│  └───────┬───────┘  └───────┬────────┘  └──────────┬───────────┘   │
│          │  React + TypeScript + Vite + TanStack Query + Recharts   │
└──────────┼──────────────────┼──────────────────────┼───────────────┘
           │   REST API       │                       │
           ▼   (HTTP/JSON)    ▼                       ▼
┌─────────────────────────────────────────────────────────────────────┐
│                      FastAPI 后端 (Python 3.12)                      │
│                                                                     │
│  ┌──────────────────────────────────────────────────────────────┐   │
│  │                     API 路由层 (平台底座)                      │   │
│  │  /tasks  /runs  /approvals  /prompts  /providers  /data      │   │
│  │  /knowledge  /catalog  /health                                │   │
│  └──────────────────────────┬───────────────────────────────────┘   │
│                             │                                       │
│  ┌──────────────────────────▼───────────────────────────────────┐   │
│  │                  四层智能模块                                  │   │
│  │                                                              │   │
│  │  ┌─────────────────────────────────────────────────────┐    │   │
│  │  │          Agent Orchestration Layer                  │    │   │
│  │  │  AgentOrchestrator                                  │    │   │
│  │  │  • 接收 Task，加载 Prompt Version                   │    │   │
│  │  │  • LLM 调用循环（最多 20 轮）                        │    │   │
│  │  │  • 解析 tool_calls，分发到工具层                     │    │   │
│  │  │  • 审批等待与恢复（注入决策摘要消息）                  │    │   │
│  │  │  • 持久化 ToolCall / AgentRun / final summary       │    │   │
│  │  └──────────────────────┬──────────────────────────────┘    │   │
│  │                         │                                   │   │
│  │  ┌──────────────────────▼──────────────────────────────┐    │   │
│  │  │          MCP Tool Execution Layer                   │    │   │
│  │  │  TOOL_REGISTRY (22 tools)                           │    │   │
│  │  │                                                     │    │   │
│  │  │  DB 探索    │ DB 分析        │ DB 写（需审批→真执行）  │    │   │
│  │  │  list_tables│ get_price_stats│ insert_price_data     │    │   │
│  │  │  get_dataset│ check_data_   │ update_price_data      │    │   │
│  │  │   _catalog  │   freshness   │ delete_prices          │    │   │
│  │  │  describe_  │ get_missing_  │ backfill_market_data   │    │   │
│  │  │    table    │   dates       │                        │    │   │
│  │  │  list_      │ detect_price_ │ 平台写（需审批）        │    │   │
│  │  │    tickers  │   anomalies   │ write_code             │    │   │
│  │  │  query_db   │ compare_      │ create_pr              │    │   │
│  │  │             │   tickers     │ trigger_deploy         │    │   │
│  │  │             │               │                        │    │   │
│  │  │             │               │ 外部工具（只读）         │    │   │
│  │  │             │               │ fetch_market_data      │    │   │
│  │  │             │               │ check_github_status    │    │   │
│  │  │             │               │ check_copilot_k8s_     │    │   │
│  │  │             │               │   status               │    │   │
│  │  │             │               │ check_k8s_status       │    │   │
│  │  │             │               │ retrieve_docs          │    │   │
│  │  └──────────────────────┬──────────────────────────────┘    │   │
│  │                         │                                   │   │
│  │  ┌──────────────────────▼──────────────────────────────┐    │   │
│  │  │          Knowledge Layer                            │    │   │
│  │  │  retrieve_knowledge(query, role_profile, scope)     │    │   │
│  │  │  • pgvector cosine distance top-k 检索              │    │   │
│  │  │  • 按 role_profile / knowledge_scope 过滤           │    │   │
│  │  │  • 返回 chunk content / score / source document     │    │   │
│  │  │  • embedding: api-proxy-embedding → fallback local  │    │   │
│  │  └──────────────────────┬──────────────────────────────┘    │   │
│  │                         │                                   │   │
│  │  ┌──────────────────────▼──────────────────────────────┐    │   │
│  │  │          Role-based Prompt Layer                    │    │   │
│  │  │  resolve_prompt_for_role(role_profile)              │    │   │
│  │  │  • 按 role 查 active PromptVersion                  │    │   │
│  │  │  • financial_researcher: 研究分析、结论归纳           │    │   │
│  │  │  • financial_data_engineer: 数据质量、pipeline 诊断  │    │   │
│  │  │  • Run 绑定实际使用的 Prompt Version ID              │    │   │
│  │  └─────────────────────────────────────────────────────┘    │   │
│  └──────────────────────────────────────────────────────────────┘   │
└──────────────────────────────┬──────────────────────────────────────┘
                               │  SQLAlchemy Async + asyncpg
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│                   PostgreSQL 16 + pgvector                          │
│                                                                     │
│  业务状态表                    │  知识库                             │
│  tasks                        │  knowledge_documents                │
│  agent_runs                   │  knowledge_chunks (embedding 1536d) │
│  tool_calls                   │                                     │
│  approval_requests            │  Prompt 管理                        │
│                               │  prompt_templates                   │
│  行情数据                      │  prompt_versions                    │
│  demo_prices                  │  数据资产语义层                      │
│  dataset_catalog              │                                     │
└─────────────────────────────────────────────────────────────────────┘
           │                          │                    │
           ▼                          ▼                    ▼
┌──────────────────┐   ┌─────────────────────┐   ┌──────────────────┐
│   LLM Providers  │   │   外部数据/平台服务   │   │ Embedding Provider│
│   (via litellm)  │   │                     │   │                  │
│                  │   │  Yahoo Finance API  │   │ api-proxy-       │
│  Gemini 3 Pro   │   │  GitHub API         │   │   embedding      │
│  Claude Sonnet  │   │  K8s / Argo CD      │   │ (text-embedding- │
│  GPT-5          │   │  (via Memex MCP)    │   │  3-small)        │
│                  │   │                     │   │ ↓ fallback       │
│  aicanapi.com   │   │                     │   │ local_hashing    │
│  代理转发        │   │                     │   │  -1536           │
└──────────────────┘   └─────────────────────┘   └──────────────────┘
```

---

## 核心数据流：一次 Agent Run 的完整生命周期

首页 `Show Detailed Architecture` 展示的是一张面向演示的 sequence diagram。它把真实执行链路压缩成五条 lifeline：

- **Frontend UI**：提交任务、轮询 Run 状态、展示 Final Summary / Tool Timeline / Knowledge Evidence
- **Agent Orchestrator**：按角色加载 active prompt，驱动 LLM tool-calling loop，处理审批等待和恢复
- **MCP Tool Layer**：通过 `TOOL_REGISTRY` 分发 `query_db`、`retrieve_docs`、`get_dataset_catalog`、`check_copilot_k8s_status` 等工具，并执行只读/写入策略
- **Knowledge + Prompt**：负责 `resolve_prompt_for_role(...)` 和 `retrieve_docs(...)` 对应的 prompt 路由与 pgvector RAG 检索
- **Postgres + K8s**：PostgreSQL/pgvector 持久化业务状态、Prompt、Catalog、Knowledge chunks；本地 k3s 提供 `check_copilot_k8s_status` 的只读运行状态

这张图里有两个**简化抽象**需要理解：

- `Agent Orchestrator` 这条 lifeline **合并了 FastAPI API Router + 后台 AgentOrchestrator**
  - 所以 `01 Create Task + AgentRun` 实际上先落到 `/tasks` 和 `/tasks/{id}/run` API，再由后台 orchestrator 接手
  - `12/13 Poll GET /runs/:id and /tool-calls` 也是 UI 轮询 API，再返回 Run/ToolCall 数据
- `05/06` 和 `07/08` 是 **optional branches**
  - LLM 这一轮如果选的是 DB/K8s/Catalog 类工具，就走 `05/06`
  - 如果选的是 `retrieve_docs`，就走 `07/08`
  - 实际 Agent loop 中这两个分支可以跨多轮交替出现，不是每次 run 都固定按一条单一路径走完

如果要按图从上到下口头讲，一条主线就是：

1. UI 创建 Task + AgentRun，并传入 `role_profile`
2. Agent 根据 `role_profile` 调 `resolve_prompt_for_role(...)` 拿到 `system_prompt` 和 `prompt_version_id`
3. Agent 进入 LLM tool-calling loop，选择下一个工具并通过 `TOOL_REGISTRY` 分发
4. 如果是 DB/Catalog/K8s 工具，Tool Layer 去 Postgres 或本地 k3s 读取结构化状态
5. 如果是知识检索工具，Tool Layer 调 `retrieve_docs(...)`，由 Knowledge Layer 做 pgvector top-k 检索并返回 sources/scores
6. Tool Layer 把工具结果返回 Agent；如果触发写操作，则返回 ApprovalRequest / WriteToolError 并暂停等待人工决策
7. Agent 在执行过程中**增量持久化** ToolCalls、Approvals、Prompt Version；run 结束时写入 Final Summary
8. UI 通过 `/runs/{id}` 和 `/runs/{id}/tool-calls` 轮询状态，最终展示 Markdown 报告、图表、知识证据和审批轨迹

```
用户在 Workspace 提交任务
        │
        ▼
POST /tasks → 创建 Task (role_profile, description)
        │
        ▼
POST /tasks/{id}/run → 创建 AgentRun，后台异步启动 AgentOrchestrator
        │
        ▼
┌───────────────────────────────────────────────┐
│           AgentOrchestrator._agent_loop       │
│                                               │
│  1. resolve_prompt_for_role → 加载 System Prompt│
│     记录 prompt_version_id                    │
│                                               │
│  2. litellm.completion(messages, tools=TOOLS) │
│     ↓ LLM 返回 tool_calls                     │
│                                               │
│  3. 对每个 tool_call:                          │
│     ├─ 只读工具 → call_tool() 立即执行          │
│     │   记录 ToolCall(status=completed)        │
│     └─ 写工具 → WriteToolError                 │
│         创建 ApprovalRequest(pending)          │
│         记录 ToolCall(status=blocked)          │
│         run.status = awaiting_approval        │
│                                               │
│  4. [等待] 独立 poll 循环等待审批（不占 LLM 迭代）│
│                                               │
│  5. 用户在前端 approve/reject                  │
│     → approvals.py 执行真实 SQL（write_db）   │
│     → ToolCall.status = approved/rejected     │
│     → run.status = running                   │
│                                               │
│  6. 注入审批决策摘要消息                        │
│     继续 LLM 调用                             │
│                                               │
│  7. finish_reason=stop → _complete_run        │
│     记录 final_summary                        │
│     超迭代上限 → _fail_run (status=failed)    │
└───────────────────────────────────────────────┘
        │
        ▼
前端轮询 GET /runs/{id} + /runs/{id}/tool-calls
展示 Tool Timeline、Knowledge Evidence、Final Summary、图表
```

---

## 审批门控机制

```
REQUIRES_APPROVAL = {
    write_code, create_pr, trigger_deploy,   # 平台写操作
    write_db, modify_pipeline                 # 数据写操作
}

工具调用
    │
    ├─ 工具名在 REQUIRES_APPROVAL？
    │       YES → 直接 raise WriteToolError → ApprovalRequest(pending)
    │       NO  → call_tool() 执行
    │               │
    │               └─ 执行时抛出 WriteToolError？
    │                       YES → ApprovalRequest(pending)
    │                       NO  → ToolCall(completed)
    │
    └─ run.status = awaiting_approval
            │
            ├─ 用户 approve → 执行真实 SQL → ToolCall(approved) → run = running
            └─ 用户 reject  → ToolCall(rejected) → run = running
                    │
                    └─ LLM 收到决策摘要 → 继续完成任务
```

---

## 工具体系（22 个）

### DB 探索类（只读）
| 工具 | 功能 |
|------|------|
| `list_tables` | 列出数据库所有表 |
| `get_dataset_catalog(table_name)` | 读取共享 Data Catalog 语义元数据、字段解释、freshness、ticker coverage、sample rows |
| `describe_table(name)` | 表结构、行数、sample data |
| `list_tickers` | demo_prices 中的 ticker 及日期范围 |
| `query_db(sql)` | 自由 SELECT，最多 100 行 |

### DB 分析类（只读）
| 工具 | 功能 |
|------|------|
| `get_price_stats(ticker, days)` | avg_return / volatility / max_drawdown / PnL |
| `check_data_freshness(table)` | 最新记录时间、fresh/stale 判断 |
| `get_missing_dates(ticker, start, end)` | 时序缺口检测，覆盖率 % |
| `detect_price_anomalies(ticker, days, z)` | 收益率异常值（Z-score 超阈值） |
| `compare_tickers(tickers, days)` | Pearson 相关矩阵 + 多 ticker 核心统计 |

### DB 写操作（需人工审批，审批通过后真正执行 SQL）
| 工具 | 功能 |
|------|------|
| `insert_price_data(ticker, date, close, ...)` | 写入单行价格记录 |
| `update_price_data(ticker, date, close?, returns?, pnl?)` | 修正已有价格记录，任意字段组合 |
| `delete_prices(ticker, before_date?)` | 删除价格记录 |
| `backfill_market_data(ticker, days)` | Yahoo Finance 批量拉取并写入 demo_prices |

### 外部工具（只读）
| 工具 | 功能 |
|------|------|
| `fetch_market_data(ticker, days)` | Yahoo Finance 日线行情拉取 |
| `retrieve_docs(query)` | pgvector RAG 知识文档检索 |
| `check_github_status(repo)` | GitHub PR / CI 状态 |
| `check_copilot_k8s_status()` | 仅检查本地 Copilot namespace 的 pod/service/PVC/events/backend health，自检工具，namespace-scoped read-only |
| `check_k8s_status(namespace)` | K8s Pod 健康状态 |

### 平台写操作（需人工审批）
| 工具 | 功能 |
|------|------|
| `write_code(file_path, content)` | 写入代码文件 |
| `create_pr(title, body, branch)` | 创建 GitHub PR |
| `trigger_deploy(app_name, revision)` | 触发 Argo CD 部署 |

---

## 技术栈

| 层次 | 技术 |
|------|------|
| **前端** | React 18 + TypeScript + Vite + TanStack Query + Recharts + Tailwind CSS |
| **后端** | Python 3.12 + FastAPI + SQLModel + SQLAlchemy Async + asyncpg |
| **LLM 接入** | litellm（支持 Gemini / Claude / GPT provider 切换） |
| **数据库** | PostgreSQL 16 + pgvector（业务状态 + 向量检索一体） |
| **向量检索** | pgvector cosine distance，1536 维 embedding |
| **容器化** | Docker + Docker Compose，绑定 Tailscale IP |
| **工具层** | 自定义 Tool Registry + OpenAI function calling 格式 |

---

## 目录结构

```
investment-research-copilot/
├── backend/
│   └── app/
│       ├── api/routes/          # FastAPI 路由（平台底座）
│       │   ├── tasks.py
│       │   ├── runs.py
│       │   ├── approvals.py     # 审批门控 + run resume 逻辑
│       │   ├── prompts.py
│       │   ├── providers.py
│       │   ├── catalog.py
│       │   ├── knowledge.py
│       │   └── data.py
│       ├── agent/               # Agent Orchestration Layer
│       │   └── agent_orchestrator.py
│       ├── tools/               # MCP Tool Execution Layer
│       │   ├── mcp_client.py    # TOOL_REGISTRY + call_tool
│       │   ├── db_tool.py       # 11 个 DB 工具实现
│       │   └── write_tool_error.py
│       ├── knowledge/           # Knowledge Layer
│       │   └── retrieval.py
│       ├── prompts/             # Role-based Prompt Layer
│       │   └── role_profiles.py
│       ├── models/              # SQLModel ORM 模型
│       ├── db/                  # DB 连接 + 迁移
│       ├── core/                # 配置
│       └── services/            # 薄封装 shim（re-export）
│           ├── catalog_service.py
│           ├── llm_provider.py  # TOOLS schema + litellm 封装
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
│   ├── architecture.md          # 本文档
│   ├── jd-mapping.md
│   └── roadmap.md
└── docker-compose.yml
```
