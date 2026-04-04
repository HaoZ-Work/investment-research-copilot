# JD Mapping — AI Engineer（资管/金融科技方向）

本文档将 Investment Research Copilot 项目的具体实现，逐条对应 AI Engineer 岗位描述（JD）中的核心要求，说明每个能力点在项目中的体现位置和可验证路径。

---

## 一、LLM / GenAI 全栈开发

### JD 要求
> 具备端到端构建生产级 GenAI 应用的能力，包括前端交互、后端编排和模型接入。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| 多模型 Provider 支持 | `app/services/llm_provider.py` — litellm 封装，支持 Gemini / Claude / GPT 动态切换 | `GET /providers` 接口；前端 Provider 切换按钮 |
| OpenAI function calling 格式 | `TOOLS` 列表（22 个工具的 JSON Schema）+ litellm 自动转换各 provider 原生格式 | `app/services/llm_provider.py` |
| 全栈闭环 | React Workspace → FastAPI → PostgreSQL → LLM → 工具执行 → 前端展示 | 端到端提交任务，观察 Run Detail |
| 异步后端 | `asyncio` + `asyncpg` + `SQLAlchemy Async` | `app/agent/agent_orchestrator.py` — `async def _agent_loop` |

---

## 二、AI Agent 设计与编排

### JD 要求
> 能设计和实现 AI Agent 工作流，包括工具调用、上下文管理、多轮对话和错误处理。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| Agent loop 设计 | `AgentOrchestrator._agent_loop` — 最多 20 轮迭代，支持 finish_reason 终止 | `app/agent/agent_orchestrator.py` |
| 工具路由 + 分发 | `call_tool(tool_name, tool_input)` → TOOL_REGISTRY 动态分发 | `app/tools/mcp_client.py` |
| 多轮对话历史管理 | `messages` 列表维护，工具结果正确注入 assistant/tool role | orchestrator `_agent_loop` |
| 审批阻断 + 恢复 | WriteToolError → ApprovalRequest → 等待 → 注入决策摘要 → 继续 | `approvals.py` + orchestrator |
| Gemini 多轮 workaround | 工具结果以 user message 注入，避免 Gemini multi-part 格式错误 | orchestrator `is_gemini` 分支 |
| 错误隔离 | 工具执行 try/except 与 DB 持久化 try/except 分离，互不干扰 | orchestrator L160–L185 |

---

## 三、MCP（Model Context Protocol）/ 工具层

### JD 要求
> 熟悉 MCP 架构，能构建工具注册、调度和策略执行层。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| 工具注册中心 | `TOOL_REGISTRY: dict[str, Callable]` — 22 个工具统一注册 | `app/tools/mcp_client.py` |
| 审批策略 | `REQUIRES_APPROVAL: set[str]` — 写工具永远阻断，读工具直接执行 | 提交 insert/delete 任务观察 blocking |
| WriteToolError 机制 | 写工具抛出 `WriteToolError(action_type, payload)`，Agent 层捕获并路由 | `app/tools/write_tool_error.py` |
| 工具分层 | DB 探索 / DB 分析 / DB 写（CRUD）/ 外部工具 / 平台写 — 五类清晰分层 | `app/tools/db_tool.py` + `mcp_client.py` |
| 外部 MCP / 运维工具集成入口 | `check_copilot_k8s_status`（本地 k3s 自检）+ `check_k8s_status` / `retrieve_docs` 预留 Memex MCP URL 接口 | `app/tools/k8s_tool.py` + `app/core/config.py` |

---

## 四、RAG / 知识检索

### JD 要求
> 能构建 RAG pipeline，包括文档切片、向量化、检索和结果注入。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| 向量存储 | `knowledge_chunks.embedding` — pgvector 1536 维向量 | Knowledge Docs 页面 → RAG Search Test |
| Embedding 生成 | `api-proxy-embedding / text-embedding-3-small`，fallback `local_hashing-1536` | `app/services/embedding_provider.py` |
| 检索接口 | `retrieve_knowledge(query, role_profile, knowledge_scope)` — cosine distance top-k | `app/knowledge/retrieval.py` |
| 文档管理 | 内置 Markdown 文档平台，发布后切 chunk，可重建索引 | Knowledge Docs 页面新增/编辑/发布 |
| 结果注入 Agent | `retrieve_docs` 工具调用返回 chunks + source，注入 LLM context | Run Detail → Knowledge Evidence 面板 |
| 按角色过滤 | `knowledge_scope` + `role_profile` 双维过滤，不同角色看不同知识域 | 按 scope 搜索测试 |

### 仍待补强

- RAG 命中文档相关性评测（hit relevance benchmark）、离线 replay / regression dashboard 可在现有 eval 基础上扩展

---

## 五、Prompt 工程与版本管理（LLMOps）

### JD 要求
> 能做 Prompt 版本化管理、Role-based Prompt 路由和 Prompt 可观测性。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| Prompt Registry | `prompt_templates` + `prompt_versions` 表，支持 CRUD 和版本历史 | Prompt Registry 页面 |
| 版本激活 | `PromptVersion.is_active`，每个模板只有一个 active version | "Save & Activate" 按钮 |
| Role-based 路由 | `resolve_prompt_for_role(role_profile)` — 按 Task.role_profile 选对应角色的 active version | `app/prompts/role_profiles.py` |
| Run 绑定版本 | `AgentRun.prompt_version_id` + `rendered_prompt` — 每次 Run 记录实际使用版本 | Run Detail → System Prompt 面板 |
| Task Templates | `prompt_kind=task_template` 类型，Workspace 按角色动态展示快捷任务按钮 | Workspace 任务输入上方按钮 |
| Prompt 可观测性 | 每次 Run 的 System Prompt 可在 UI 展开查看，版本 ID 可追溯 | Run Detail 页面 |

---

## 六、数据工程能力

### JD 要求
> 熟悉 PostgreSQL，能做数据建模、SQL 查询、数据质量监控和数据管道设计。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| 数据建模 | 10 张表（tasks / agent_runs / tool_calls / approval_requests / prompt_templates / prompt_versions / demo_prices / dataset_catalog / knowledge_documents / knowledge_chunks） | `app/db/migrations/001_init.sql` |
| 只读 SQL + Guardrails | `query_db(sql)` — SELECT-only、`QUERYABLE_TABLES` 表白名单、危险 SQL 关键字拦截、最多 100 行截断、`policy/scope` 审计标记 | 提交合法/非法 SQL 查询任务 |
| 数据新鲜度监控 | `check_data_freshness(table)` — fresh/stale 判断，stale 阈值可配 | DB tool 调用结果 |
| 时序缺口检测 | `get_missing_dates(ticker, start, end)` — 工作日缺口 + 覆盖率 % | 数据工程师 Task Template |
| 异常值检测 | `detect_price_anomalies(ticker, days, z)` — Z-score 超阈值日期 | DB tool 调用结果 |
| 多资产相关性 | `compare_tickers(tickers, days)` — Pearson 相关矩阵，纯 Python 实现 | DB tool 调用结果 |
| 受控写入（完整 CRUD） | `insert_price_data` / `update_price_data` / `delete_prices` / `backfill_market_data` — 四个写工具 100% 触发 ApprovalRequest；审批通过后 `_execute_approved_write` 执行真实 SQL | 写操作任务 → 审批卡片 → 执行结果 |
| 外部行情接入 + 写回 | `fetch_market_data` — Yahoo Finance API 只读；`backfill_market_data` — 拉取后审批写回 `demo_prices`，幂等批量 INSERT | NVDA 等未入库 ticker 查询；backfill 任务 |
| Async DB 访问 | `AsyncSessionLocal` + `SQLAlchemy text()` — 全链路异步 | `app/db/database.py` |
| 数据资产语义层 | `dataset_catalog` + `get_dataset_catalog` + `catalog_service.py`，人和 Agent 共用表业务定义/字段解释/freshness/coverage | Data Catalog 页面 + Data Engineer Run Tool Timeline |

### 仍待补强

- 增加 **Pipeline Catalog / Lineage / Pipeline Run Status**，覆盖“这张表由哪个 pipeline 生产、依赖哪些上游、最近一次运行是否成功、是否有 SLA 风险”

---

## 七、前端工程能力

### JD 要求
> 能开发数据密集型前端，包括实时状态更新、图表可视化和交互式工作台。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| 实时状态轮询 | TanStack Query refetchInterval — Run 状态每 2 秒刷新，完成后停止轮询 | 提交任务观察状态实时变化 |
| 图表可视化 | Recharts LineChart — 按 ticker 自动拆分，支持 close / returns / pnl 切换 | Workspace 右侧结果区 |
| 产品首页 + 架构讲解 | HomePage 首页集中展示产品卖点、架构 Flow 和可展开 Sequence Diagram，左上角标题可回首页 | 点击 `Investment Research Copilot` 标题和 `Show Detailed Architecture` |
| 审批交互 | ApprovalCard 组件 — 展示 payload 详情 + Approve/Reject 按钮 | 写操作任务触发后的审批卡片 |
| Tool Timeline | ToolTimeline 组件 — 颜色区分只读(绿)/写操作(橙)/审批(红/黄) | Run Detail 页面 |
| 知识证据展示 | KnowledgeEvidence 组件 — query / source / score / chunk 内容完整展示 | Run Detail → Knowledge Evidence |
| Data Catalog UI | 表列表、schema、字段解释、freshness、ticker coverage、sample rows、Ask Agent 预填任务 | Data Catalog 页面 |
| Markdown 渲染 | Final Summary Markdown 实时预览 | Workspace 右侧 + Run Detail |
| 路由 + 状态管理 | React Router v6 + TanStack Query + URL 参数 | task/run URL 直接访问 |
| Playwright E2E | 3 条端到端用例覆盖 Workspace、Approval、Knowledge Docs、Data Catalog；后端 `e2e-mock` provider 保证结果稳定 | `cd frontend && npm run test:e2e` |

---

## 八、云原生 / DevOps 意识

### JD 要求
> 了解容器化、CI/CD、Kubernetes 和云部署。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| Docker 容器化 | `Dockerfile`（前端 + 后端各一个）+ `docker-compose.yml` | `docker-compose up -d` |
| 服务编排 | docker-compose 含 postgres / backend / frontend，网络隔离，healthcheck | compose 文件 |
| 启动自动化 | backend 启动前自动执行 migrate + seed（Yahoo Finance 真实数据） | compose command 字段 |
| Tailscale 网络 | 绑定 Tailscale IP，多机可访问 | `TAILSCALE_HOST_IP` 环境变量 |
| 本地 k3s 自检 | `check_copilot_k8s_status` 工具 — 固定检查 `investment-copilot-demo` namespace，pod/service/PVC/events/backend health，非集群环境优雅返回 `k8s_unavailable` | Data Engineer `Copilot k3s self-check` 任务 |
| 外部 K8s 状态检查扩展口 | `check_k8s_status` 工具 — 调用 Memex MCP K8s API，mock 可用 | 平台运维类扩展任务 |
| Argo CD 集成 | `trigger_deploy` 工具 — 审批后触发 Argo CD sync | 部署审批任务 |
| GitHub Actions | `check_github_status` 工具 — 查 CI 状态和 open PRs | CI 状态检查任务 |

---

## 九、安全与治理

### JD 要求
> 重视 AI 系统的安全性，能实现权限控制和操作审计。

### 项目实现

| 能力点 | 实现位置 | 可验证方式 |
|--------|----------|------------|
| 写操作强制门控 | `REQUIRES_APPROVAL` 集合 + `WriteToolError` 机制 — 高风险操作 100% 阻断 | 任何写操作均触发审批 |
| SQL 注入防护 | `query_db` SELECT-only + `QUERYABLE_TABLES` 表白名单 + 危险 SQL 关键字拦截 + `policy/scope` 审计标记；`describe_table` 正则白名单校验表名，内部表仅允许 schema inspection、不返回 sample rows | 尝试非 SELECT 语句、查询非白名单表、查询内部审计表、传入非法表名 |
| 审计追踪 | 每个 ToolCall / ApprovalRequest 全程记录（input/output/status/decided_by/decided_at） | Run Detail Tool Timeline |
| Prompt 版本审计 | Run 绑定实际使用的 Prompt Version ID，可事后追溯 | `AgentRun.prompt_version_id` |
| 决策留存 | `ApprovalRequest.decided_by` + `decided_at` — 审批人和时间永久记录 | `approval_requests` 表 |

### 仍待补强

- 基础 Tool Guardrails 已完成；如继续加强，可将 `query_db` 从“表级白名单 + 关键词拦截”进一步升级到 **字段级白名单、SQL AST parser 校验、可配置 action scope policy**

---

## 十、可以在面试中直接引用的项目 Bullet

> 以下为简历/面试口头描述示例，可按目标岗位侧重调整。

**AI Agent 方向：**
- 设计并实现了基于 function calling 的单 Agent 编排框架，支持 22 个工具（DB 探索/分析/完整 CRUD、市场数据与写回、RAG 检索、GitHub/K8s 状态检查与 Copilot 自检），内置审批门控和 LLM 续跑机制；审批等待不消耗 LLM 迭代次数，迭代上限触发时正确标记为 `failed`
- 解决了 Gemini 多轮 tool calling 格式兼容问题，通过 user message 注入工具结果，实现跨 provider 统一 Agent 逻辑

**LLMOps 方向：**
- 实现了 Prompt Registry（版本化管理 + Role-based 路由 + Run 绑定 Version ID），每次 Agent Run 可完整回溯使用的 Prompt、工具调用链、审批决策和最终摘要
- 工具调用全程异步持久化（ToolCall trace），支持 approved/rejected/completed/failed 四种终态追踪
- 构建了完整 Prompt Eval Benchmark 闭环：支持 role_prompt（固定 benchmark task 集，3×2=6 次 agent run 对比 system prompt 效果）和 task_template（版本内容即任务描述，对比任务描述质量）两种 eval 模式；评测指标包含 tool_call_count / tool_success_rate / final_summary_length / duration_seconds；通过 `force_prompt_version_id` 绑定指定版本，跑完后前端展示比较表格和 BarChart，实现"改了 Prompt，Agent 变好了还是变差了"的量化闭环

**数据工程方向：**
- 构建了面向数据工程师的 AI Agent 工具集：数据新鲜度监控、时序缺口检测、收益率异常值识别（Z-score）、多资产相关矩阵——均通过 LLM 自然语言调用，无需手写 SQL
- 实现了受控数据写入机制（完整 CRUD）：insert / update / delete / backfill 四类写操作 100% 触发人工审批；审批通过后 `_execute_approved_write` 执行真实 SQL，LLM 自动获知决策结果并完成任务总结

**全栈方向：**
- 端到端交付了 React + TypeScript + FastAPI + PostgreSQL + pgvector 的 Agentic AI 全栈系统，Docker Compose 一键拉起，含实时状态轮询、审批交互、Recharts 图表和 Markdown 报告渲染

## 十一、下一步最值得优先补齐的 JD Gap

| 优先级 | 建议补齐能力 | 为什么重要 | 建议实现形态 |
|--------|--------------|------------|--------------|
| P0 ✅ | Run Replay + Prompt/RAG Evaluation | 直接对应 JD 的 LLMOps、Prompt Engineering、RAG 质量评测，能证明不是一次性 demo | `benchmark_tasks` / `eval_runs` / `eval_run_items` + Eval Benchmark UI（含 role_prompt / task_template 双模式、比较表格、BarChart）已完成 |
| P0 ✅ | pytest + Playwright 测试闭环 | JD 明确要求单元/集成/E2E 测试能力；46 个后端 pytest、10 个前端 vitest、3 条 Playwright E2E 已完成；`e2e-mock` provider 让 UI/审批/状态流转测试可确定性复现 | 后续可接入 CI 并继续扩展 Run Detail / Prompt Eval E2E |
| P1 | Pipeline Catalog / Lineage / Run Status | 把 Data Catalog 从“表画像”升级到“数据生产链路治理”，更像企业数据平台 | `pipeline_catalog` / `pipeline_runs` / lineage edges + UI |
| P1 △ | Tool Guardrails 进阶强化 | 基础 SQL Guardrails 和审批门控已完成；进一步做字段级白名单、AST 级 SQL 校验和可配置 action scope policy，会更接近企业级治理平台 | 字段级白名单、SQL AST parser、tool scope policy 配置化 |
| P2 | Demo Script + 英文项目叙事 | 方便面试快速讲清架构、亮点、取舍和 trade-offs | `docs/demo-script.md` + README/JD Mapping 英文摘要 |
