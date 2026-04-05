# 投资研究 Copilot

English version: [../../README.md](../../README.md)

这是一个面向 **AI Engineer** 求职作品集的全栈 Agentic AI 项目，用来展示我在 **GenAI 全栈应用、Agent 编排、RAG、工具治理、数据工程、测试工程化和云原生部署** 方面的能力。

项目采用一个单 Agent 架构，但具备完整的企业应用闭环：用户创建任务，系统按角色路由 Prompt，LLM 调用工具查询数据/检索知识/执行受控操作，系统记录 Tool Call、Prompt Version、Approval、Knowledge Evidence 和 Final Summary，并在前端工作台中展示。

## 项目定位

这个项目不是某家公司的内部系统复刻版，而是一个 **portfolio-grade proof project**：

- 展示我能否端到端构建一个 **可运行的 Agentic AI 产品**
- 展示我是否理解 **Prompt / RAG / Tool Layer / Approval / Audit / Eval**
- 展示我能否把 **前端、后端、数据库、测试、部署** 串成一个逻辑闭环

## 典型演示场景

- **Financial Researcher**
  - 检索研究 SOP 和知识文档
  - 查询市场数据和收益表现
  - 生成带来源引用的 Markdown investment memo 和图表

- **Financial Data Engineer**
  - 检查数据集 schema、freshness、ticker coverage 和数据质量
  - 在人工审批后执行受控数据写入，例如 backfill 或定点修正
  - 查看 Tool Timeline、Approval 和最终执行总结

- **Copilot Self-Check**
  - 通过工具层接入本地 k3s 只读自检能力
  - 检查 Copilot 自己的 backend/frontend/postgres 健康状态
  - 输出 incident-style Markdown 诊断报告

## 这个项目重点展示什么

- **Agent orchestration**
  - 单 Agent + 角色化 Prompt 路由 + 工具调用 + 审批恢复

- **RAG and knowledge grounding**
  - 内置 Knowledge Docs + pgvector 检索 + Knowledge Evidence

- **Controlled tool execution**
  - 读工具直接执行，写工具进入 ApprovalRequest，工具调用全程审计

- **Data application design**
  - Data Catalog、研究数据查询、结果图表、Markdown 报告输出

- **Engineering quality**
  - pytest、Vitest、Playwright E2E、Docker Compose、本地 k3s demo

## 当前状态

项目当前已经不是只有规划文档，已经具备一条可运行的 MVP 主链路，并已经补上了 Prompt Eval、测试工程化和公开仓库清理等关键工程能力。

## 当前已实现功能

- **Home Page**
  - 介绍这个 Copilot 的核心能力、产品卖点和架构流转方式
  - 保留一张 5 步 Architecture Flow 总览图
  - 支持展开一张 sequence diagram 风格的详细架构图，用于讲清楚 Frontend / Agent / Tool / Knowledge / Postgres+K8s 之间的调用和返回链路
  - 左上角 `Investment Research Copilot` 标题可点击回首页

- **Agent Workspace**
  - 创建研究任务 Task
  - 选择 Role Profile：`financial_researcher` / `financial_data_engineer`
  - 不同 Role Profile 展示不同默认任务建议，任务建议来自 Prompt Registry 里的 `Task Templates`
  - 一键启动 Agent Run
  - 查看最近任务状态
  - 查看待审批操作
  - 在右侧预览区查看 Final Summary Markdown 报告、Knowledge Evidence、按 ticker 拆分的结果图表

- **Run Detail**
  - 查看本次 Run 的状态、开始/结束时间
  - 查看用户输入的 User Prompt
  - 查看本次执行使用的 System Prompt / Prompt Version
  - 查看 Tool Call Timeline
  - 查看 Knowledge Evidence：本次 `retrieve_docs` 使用的 query、命中文档、chunk score、source chunk 内容
  - 查看 Final Summary
  - 支持从 `task_id` 自动回退找到对应 latest run

- **Prompt Registry**
  - 按角色维护 `Role Prompts` 和 `Task Templates`
  - 新增 Prompt Template
  - 编辑并保存新的 Prompt Version
  - 激活某个 Prompt Version
  - Run 会记录实际使用的 Prompt Version

- **Knowledge Docs**
  - 内置轻量 Markdown 文档平台
  - 按 `role_profile` / `knowledge_scope` / `tags` 管理知识文档
  - 支持文档新增、编辑、发布、重建索引
  - 支持在页面里直接测试 pgvector RAG chunk 召回结果和 score

- **Data Catalog**
  - 以产品化方式展示业务表元数据、字段解释、freshness、row count、ticker coverage、sample rows 和数据质量摘要
  - 支持对单表重新运行 profile
  - 支持从表详情一键跳回 Workspace，并自动预填面向 `financial_data_engineer` 的数据审计任务

- **后端 Agent 编排**
  - FastAPI 提供 Task / Run / Approval / Prompt / Data / Catalog / Knowledge / Provider API
  - `AgentOrchestrator` 负责执行 Agent loop
  - 通过 `litellm` 对接当前激活的模型提供方
  - 支持 Gemini / Claude / GPT provider 切换
  - 自动记录每次工具调用 ToolCall
  - 只读工具直接执行，写操作工具进入人工审批

- **工具能力（共 22 个）**

  DB 探索类（只读）：
  - `list_tables`: 列出数据库所有表
  - `get_dataset_catalog(table_name)`: 从共享 Data Catalog 语义层读取表业务说明、字段解释、freshness、ticker coverage、sample rows 和数据质量摘要
  - `describe_table(table_name)`: 返回表结构（列名/类型/nullable）、行数、最多 3 行 sample data
  - `list_tickers`: 列出 `demo_prices` 中所有 ticker 及日期范围和记录数
  - `query_db(sql)`: 执行只读 SELECT，最多返回 100 行；已内置表白名单、危险 SQL 关键字拦截、`policy/scope` 审计标记

  DB 分析类（只读）：
  - `get_price_stats(ticker, days)`: 统计摘要 — avg_return、volatility、max_drawdown、total_pnl、price_change_pct
  - `check_data_freshness(table_name)`: 数据新鲜度检查 — 最新记录时间、距今天数、fresh/stale 判断
  - `get_missing_dates(ticker, start_date, end_date)`: 时序缺口检测 — 缺失工作日列表 + 覆盖率 %
  - `detect_price_anomalies(ticker, days, z_threshold)`: 收益率异常值检测（Z-score 超阈值的日期）
  - `compare_tickers(tickers, days)`: 多 ticker 对比 — Pearson 相关矩阵 + 各 ticker 核心统计

  DB 写操作（需人工审批，审批通过后真正执行 SQL）：
  - `insert_price_data(ticker, date, close, ...)`: 写入单行价格记录，触发审批流程
  - `update_price_data(ticker, date, close?, returns?, pnl?)`: 修正已有价格记录（close/returns/pnl 任意组合），触发审批流程；典型用法：`detect_price_anomalies` 发现异常后定点修复
  - `delete_prices(ticker, before_date?)`: 删除价格记录，触发审批流程
  - `backfill_market_data(ticker, days)`: 从 Yahoo Finance 批量拉取行情并一次性写入 `demo_prices`，触发审批流程

  外部工具：
  - `fetch_market_data(ticker, days)`: 从 Yahoo Finance 拉取最近日线数据并返回结构化结果（只读，不写库）
  - `retrieve_docs(query)`: 优先从内置 Knowledge Docs 的 pgvector chunk embedding 索引检索文档/SOP/runbook，并返回 sources；如果知识库无命中且未配置 Memex，则回退 mock
  - `check_github_status(repo)`: GitHub 状态检查；未配置 token 时返回 mock 结果
  - `check_copilot_k8s_status()`: 只读检查本地 `investment-copilot-demo` namespace 下 Copilot 自身的 backend/frontend/postgres pod、service、PVC、warning events 和 backend `/health`；在非 k3s 环境下会优雅返回 `k8s_unavailable`
  - `check_k8s_status(namespace)`: K8s 状态检查；未配置 Memex 时返回 mock 结果

  高风险写操作（需人工审批）：
  - `write_code` / `create_pr` / `trigger_deploy`: 代码/PR/部署操作，默认要求人工审批

- **数据与存储**
  - PostgreSQL 存储 Task、AgentRun、ToolCall、ApprovalRequest、PromptTemplate、PromptVersion、DemoPrice、DatasetCatalog
  - PostgreSQL 也存储内置知识文档 `knowledge_documents` 和检索切片 `knowledge_chunks`
  - 启动时自动建表
  - `demo_prices` 启动时从 Yahoo Finance 拉取 MSFT/AAPL/GOOGL 真实日线数据入库，returns/PnL 由真实 close 推导，不再随机生成
  - 启动时自动 seed 4 篇示例 Knowledge Docs，并发布成可检索 chunks

- **测试**
  - 后端 pytest 覆盖 Task、Approval、MCP Client、Agent loop、RAG retrieval、`_execute_approved_write` 关键逻辑
  - 前端 Vitest 覆盖基础组件交互
  - 前端 Playwright E2E 覆盖 Workspace、Approval、Knowledge Docs、Data Catalog 主流程
  - 后端内置 `e2e-mock` deterministic provider，避免 E2E 依赖真实 LLM 输出波动
  - 前端 `npm run build` 可通过

## 当前技术栈

- **Frontend:** React + TypeScript + Vite + React Query + Recharts + Tailwind CSS
- **Backend:** FastAPI + SQLModel + SQLAlchemy Async + PostgreSQL + litellm
- **Database:** PostgreSQL + pgvector
- **Agent / Tool Layer:** 自定义工具封装 + 预留 Memex / MCP 集成入口
- **Prompt Governance:** Prompt Template / Prompt Version / Active Version 管理 + 基于 Role Profile 的 Prompt 路由 + Run 绑定 Prompt Version

## 后端四层智能模块 + 平台底座

当前后端目录按“平台底座 + 四层智能模块”组织：

- `backend/app/api`, `backend/app/db`, `backend/app/models`, `backend/app/core`: 平台底座
- `backend/app/agent`: Agent Orchestration Layer，保留单 Agent 编排
- `backend/app/tools`: MCP Tool Execution Layer，统一工具注册和审批策略
- `backend/app/knowledge`: Knowledge Layer，先提供轻量知识检索入口
- `backend/app/prompts`: Role-based Prompt Layer，同一个 Agent 按 `role_profile` 路由系统提示词

V1 默认角色是 `financial_researcher`，同时保留 `financial_data_engineer` 的 Prompt 路由扩展口；两种角色暂时共享同一套 Tool Set 和 Tool Policy。

## Agent 与 MCP/Tool 的职责边界

- **Agent 负责决策和编排**
  - 理解用户任务
  - 选择是否先查本地 DB、是否需要补充文档检索、是否需要联网拉行情
  - 判断写操作是否应该进入审批
  - 汇总工具结果并生成 Final Summary

- **Tool / MCP 负责具体执行**
  - `query_db` 负责真正执行只读 SQL，并在 Tool 层先做 SELECT-only、表白名单、危险 SQL 关键字拦截和 `policy/scope` 标注
  - `fetch_market_data` 负责请求外部行情接口并解析返回数据
  - `retrieve_docs` / `check_copilot_k8s_status` / `check_k8s_status` / `check_github_status` 负责访问对应系统或 mock / graceful fallback

当前 `fetch_market_data` 先放在后端本地 tool adapter 里实现，架构归属上属于 **Tool/MCP 层能力**。后续如果要拆成独立 MCP server，可以在不大改 Agent 决策逻辑的前提下迁移。

## Role Profile 和 Prompt 路由

- `Task.role_profile` 决定本次 Run 使用哪个角色提示词
- V1 默认 `financial_researcher`
- 暂时只有一个 `AgentOrchestrator`，不是多 Agent 架构
- Tool Policy 不按角色拆分，仍然是只读工具直接执行、写操作进入审批
- `financial_researcher` 默认聚焦研究报告、收益对比、趋势解释和数据 caveat，不主动检查 GitHub/CI/K8s
- `financial_data_engineer` 默认聚焦数据新鲜度、ticker coverage、schema/fallback 验证和受控修复建议；如果用户明确要求 Copilot 平台自检，会优先调用 `check_copilot_k8s_status`

## 本地启动

### 1. 后端

```bash
cd backend
POETRY_VIRTUALENVS_IN_PROJECT=true poetry install --no-root
POETRY_VIRTUALENVS_IN_PROJECT=true poetry run uvicorn app.main:app --host 127.0.0.1 --port 8010
```

后端会读取 `backend/.env` 中的数据库和模型配置。

### 2. 前端

```bash
cd frontend
npm install
VITE_API_URL=http://127.0.0.1:8010 npm run dev -- --host 127.0.0.1 --port 3001
```

然后访问：

- 前端页面: `http://127.0.0.1:3001`
- 后端健康检查: `http://127.0.0.1:8010/health`

### 2.1 前端 E2E 测试

Playwright E2E 默认使用 `e2e-mock` deterministic provider 来验证“UI -> API -> Agent 状态流转 -> 审批 -> 最终渲染”的主链路，而不是测试真实 LLM 的随机输出。

```bash
cd frontend
npm run test:e2e
```

### 3. Docker Compose + Tailscale 启动

当前 `docker-compose.yml` 已经支持通过 `TAILSCALE_HOST_IP` 绑定到本机回环地址或 Tailscale IP，并在后端启动时自动执行 migration + demo seed。

```bash
cd /path/to/investment-research-copilot
docker-compose up -d --build
```

默认访问地址：

- 前端页面: `http://127.0.0.1:3001`
- 后端健康检查: `http://127.0.0.1:8010/health`
- PostgreSQL: `127.0.0.1:5433`

Compose 启动时后端会按顺序执行：

1. `python scripts/migrate.py`
2. `python scripts/seed_demo_data.py`：从 Yahoo Finance 拉取真实日线行情并刷新 `demo_prices`
3. `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`

LLM provider 配置会从宿主机只读挂载到容器内 `/providers/providers.local.json`。公开仓库不内置真实 provider 文件，请通过 `.env` 里的 `LLM_PROVIDERS_FILE_HOST` 指向你本机的配置文件。

### 4. 本地 k3s 部署（Copilot Self-Check Demo）

仓库已新增 [deploy/k8s](deploy/k8s) manifests，用于把这个 Copilot 部署到本机 k3s 的 `investment-copilot-demo` namespace。

这个部署形态的重点不是引入一套泛运维平台故事，而是展示：

- Agent 的 Tool Layer 可以接入真实 K8s 运维工具
- `check_copilot_k8s_status` 只检查 Copilot 自己的 namespace，权限是 namespace-scoped read-only RBAC
- Data Engineer 可以运行 `Copilot k3s self-check` 任务，把 pod/service/PVC/event/health probe 结果整理成 Markdown 诊断报告

详细 YAML 和 apply 步骤见 [deploy/k8s/README.md](deploy/k8s/README.md)。

## 核心业务对象说明

- **Task**
  - 用户提交的一条研究/分析需求
  - 例如“对比 AAPL 和 GOOGL 最近 60 天收益”
  - 通过 `role_profile` 声明角色视角，默认 `financial_researcher`

- **AgentRun**
  - 某个 Task 的一次 Agent 执行实例
  - 记录状态、使用的 Prompt Version、渲染后的 System Prompt、最终总结、开始/结束时间

- **ToolCall**
  - 一次具体工具调用记录
  - 例如执行了一条 SQL，或者做了一次文档检索

- **ApprovalRequest**
  - 高风险写操作的人审请求
  - 例如写代码、创建 PR、触发部署

- **PromptTemplate / PromptVersion**
  - 管理可版本化的 `Role Prompts` 和 `Task Templates`
  - `prompt_kind = role_prompt` 时作为角色系统提示词，由 Agent Run 按 `Task.role_profile` 路由
  - `prompt_kind = task_template` 时作为 Workspace 可复用任务模板，用来减少重复输入
  - 每次 Run 会绑定当时实际启用的 Prompt Version，方便审计和对比

- **KnowledgeDocument / KnowledgeChunk**
  - `KnowledgeDocument` 是内置文档平台里的 Markdown 原始知识
  - `KnowledgeChunk` 是发布后生成的检索切片，按 `role_profile` 和 `knowledge_scope` 过滤召回
  - 当前 V1 已使用 `pgvector` embedding 检索；默认通过 `api-proxy-embedding` 调用 OpenAI-compatible `text-embedding-3-small` 生成 1536 维向量，若 embedding provider 不可用会自动回退到本地 `local_hashing / hashing-1536`

- **DatasetCatalog**
  - 描述业务表的 display name、业务说明、owner role、domain、字段解释和默认时间/实体列
  - `/catalog` API 会在元数据之上聚合 schema、freshness、ticker coverage、sample rows 和数据质量摘要
  - 同一份元数据也会通过 `get_dataset_catalog` 暴露给 Agent，实现“人和 Agent 共用一层 catalog 语义”

## 公开文档

| 文档 | 说明 |
|------|------|
| [../architecture.md](../architecture.md) | 英文版系统架构图、数据流、工具体系、目录结构 |
| [README.zh.md](README.zh.md) | 中文版公开 README |
| [architecture.zh.md](architecture.zh.md) | 中文版公开架构文档 |

## 当前已知限制

- `retrieve_docs` 当前 V1 已使用 `pgvector` 向量检索，默认 embedding provider 是 `api-proxy-embedding / text-embedding-3-small`；如果该 provider 不可用会自动 fallback 到 `local_hashing / hashing-1536`，如果本地知识库无命中且未配置 Memex MCP，会回退 mock
- `check_k8s_status` 在未配置 Memex MCP 时会返回 mock
- `check_copilot_k8s_status` 只面向本地 k3s 部署自检；在 Docker Compose / 非集群运行环境里会返回 `k8s_unavailable`，这是预期的优雅降级行为
- `check_github_status` 在未配置 `GITHUB_TOKEN` 时会返回 mock
- 如果 Docker 环境里没有正确挂载 provider 配置文件，Agent LLM 调用会失败；当前 compose 默认从宿主机 `LLM_PROVIDERS_FILE_HOST` 只读挂载
- `fetch_market_data` 只读拉取并返回数据给 Agent；如需持久化请让 Agent 调用 `backfill_market_data`（需审批）
- 审批通过/拒绝后，`AgentOrchestrator` 会自动注入审批决策摘要消息，LLM 得知结果后继续完成任务；等待审批的 poll 不占用 Agent 迭代次数；Agent loop 最大 LLM 调用次数为 20 次；超限时 Run 标记为 `failed`
- 前端 Run Detail 目前展示的是一次 Run 的执行结果，还没有做完整对话消息轨迹回放
- Workspace 右侧结果图表会按 ticker 分开渲染；如果 SQL 返回多 ticker 混合行，会拆成多个单 ticker 图表，避免跨 ticker 锯齿连线
- 如果你希望通过 Tailscale 或局域网访问，而不是只在本机回环地址上暴露服务，请把 `.env` 里的 `TAILSCALE_HOST_IP` 改成目标机器的地址
