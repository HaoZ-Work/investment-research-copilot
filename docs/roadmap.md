# 投资研究 Copilot 路线图

## 项目概述

这个项目的目标是构建一个全栈 **Investment Research / Analytics Copilot**，把三类能力合在一起：

- 投资研究助手的业务叙事和分析流程
- AI Ops Copilot 的平台自动化能力
- Data Agent 的数据查询、分析和可视化能力

产品层采用 **FastAPI + React + PostgreSQL**。后端智能模块按 **Agent / Tools / Knowledge / Prompts** 四层组织，平台底座保留 **API / DB / Models / Core**。工具层预留 **Memex / MCP** 集成，Prompt 通过 **Prompt Registry + Role Profile 路由** 做版本管理，部署上先支持本机直接启动和 Docker Compose，本地演示优先。

核心演示链路是：

**用户任务输入 -> 文档/SOP 检索 -> LLM 规划与工具调用 -> 风险操作人审 -> 数据查询/平台检查 -> 图表与最终总结**

高风险动作必须进入 **人工审批**，尤其是写代码、创建 PR、触发部署、修改业务数据。

## 当前 MVP 状态

当前项目已经完成 V1 的一部分核心闭环：

- 前端 Agent Workspace、Knowledge Docs、Run Detail、Prompt Registry 基础页面已实现
- Agent Workspace 已支持选择 `role_profile`
- Workspace 任务建议已改为按角色读取 Prompt Registry 里的 `Task Templates`
- Workspace 右侧已支持 Final Summary Markdown 预览、Knowledge Evidence 展示，以及从 ToolCall output 自动抽取 ticker 级结果图表
- 后端 Task / Run / Approval / Prompt / Data / Provider API 已实现
- Agent Run 可以调用 `query_db`、`fetch_market_data`、`retrieve_docs` 等工具，并记录 ToolCall
- Prompt Version 可以激活，Run 会记录实际使用的版本
- Prompt Registry 已拆成 `Role Prompts` 和 `Task Templates` 两类对象，支持在 UI 里新增模板、编辑版本、保存并激活新版本
- Knowledge Docs 已支持内置 Markdown 文档管理、发布重建索引、按角色/知识域检索测试
- Data Catalog 已支持展示 `demo_prices` 的表元数据、schema、字段解释、freshness、ticker coverage、sample rows、数据质量摘要，以及一键跳转 Workspace 预填数据审计任务
- Data Catalog 元数据已通过 `get_dataset_catalog` 暴露给 Agent；`financial_data_engineer` 默认会先查共享 catalog 语义层，再看物理 schema 和数据行
- 新增 `check_copilot_k8s_status` 自检工具和 `Copilot k3s self-check` Data Engineer 任务模板，用于只读检查本地 `investment-copilot-demo` namespace 下 Copilot 自己的 pod/service/PVC/event/backend health
- 新增 `deploy/k8s/` manifests，支持把 Copilot 部署到本机 k3s，并通过 namespace-scoped Role/RoleBinding 把自检工具权限限制在当前 demo namespace
- `retrieve_docs` 已优先从内置 `knowledge_chunks` 的 pgvector embedding 索引做向量检索并返回 sources，知识库无命中时再回退 Memex/mock
- PostgreSQL 存储核心业务对象和 demo price 数据
- `demo_prices` 已改为启动时从 Yahoo Finance 拉取真实 MSFT/AAPL/GOOGL 日线数据，不再随机生成
- 写操作工具已接入 ApprovalRequest 机制，审批通过/拒绝后 AgentOrchestrator 自动注入决策摘要消息，LLM 正确续跑完成任务；ToolCall 状态从 `blocked` 同步更新为 `approved`/`rejected`
- DB 工具已大幅扩充（共 13 个）：`list_tables`、`describe_table`、`list_tickers`、`query_db`（exploration）；`get_price_stats`、`check_data_freshness`、`get_missing_dates`、`detect_price_anomalies`、`compare_tickers`（analysis）；`insert_price_data`、`update_price_data`、`delete_prices`、`backfill_market_data`（write，需审批）—— demo_prices 实现完整 CRUD + 外部行情写回
- `query_db` Tool Guardrails 已实现基础版：SELECT-only、`QUERYABLE_TABLES` 表白名单、危险 SQL 关键字拦截、最多 100 行截断、返回 `policy=query_db_guardrail_v1` 和 `scope=read:<tables>` 审计标记；`describe_table` 对表名做正则白名单校验，内部表只返回 schema 不返回 sample rows
- 审批通过后执行真实 SQL：`_execute_approved_write` 支持 insert / update / delete / backfill 四种操作，`_to_date()` 处理 asyncpg date 类型兼容
- Agent loop 最大迭代次数从 10 提升至 20；审批等待移至内层轮询，不消耗 LLM 迭代次数；迭代上限到达时正确标记为 `failed` 而非 `completed`
- 测试工程化已完成一版主链路闭环：46 个后端 pytest 集成测试覆盖 DB 工具安全守卫、`_execute_approved_write` 四种操作、RAG 检索、approval 状态机、agent loop 全分支；10 个前端 vitest 测试覆盖 ApprovalCard 组件所有交互场景；新增 3 条 Playwright E2E 覆盖 Workspace、Approval、Knowledge Docs、Data Catalog 主流程；后端新增 `e2e-mock` deterministic provider，避免 E2E 依赖真实 LLM 输出波动；conftest.py 通过 SQLAlchemy event listener 解决 SQLite / JSONB 兼容问题
- **Prompt Eval Benchmark 已实现（LLMOps 核心闭环）**：`benchmark_tasks` / `eval_runs` / `eval_run_items` 三张表；`eval_service.py` 异步并发执行（Semaphore=2）+ 超时控制；支持两种 eval 模式：**role_prompt**（固定 3 条 benchmark task × 2 版本 = 6 次 agent run，对比不同系统提示词效果）和 **task_template**（2 个版本各跑一次，版本内容即任务描述，对比任务描述质量）；指标：tool_call_count / tool_success_rate / final_summary_length / task_completed / duration_seconds；前端 EvalPanel 含 Role Prompt / Task Template 切换、比较表格、Recharts BarChart（成功率 + 调用数对比）、3 秒轮询到 completed；`force_prompt_version_id` 参数注入 AgentOrchestrator，支持绕过 active version 路由直接指定评测版本
- Docker Compose 已支持绑定 Tailscale IP，并在 backend 启动时先执行 migration 再 seed demo data
- backend 容器已支持只读挂载宿主机 LLM provider 配置文件
- `financial_researcher` 和 `financial_data_engineer` 已有各自默认 Prompt；researcher 默认不检查平台健康，data engineer 默认偏数据质量/回退路径验证
- Gemini tool-calling、Run Detail task/run 回退、Tool Timeline 展示、User Prompt 展示等问题已修复

### 仍需优先补齐的 JD 关键能力

- **工具安全治理进阶项**：基础 SQL Guardrails 和写工具审批门控已完成；如继续加强，可在 `query_db` 上补字段级白名单、SQL AST parser 校验、可配置 action scope policy，并把 tool scope 规则产品化展示
- **Pipeline Catalog / Lineage / Run Status**：在当前 `dataset_catalog` 之上补 pipeline 元数据、上游/下游血缘、最近运行状态、SLA/freshness 风险
- **作品集包装材料**：补 demo script、架构讲解稿、英文项目 bullet，并持续更新 `jd-mapping.md`

## 产品定位

项目产品方向定义为：

**面向市场数据、策略分析、研究流程和平台状态检查的 Investment Research Copilot**

这个方向既贴近资管/投资研究场景，也能展示 AI Agent、MCP、数据工程、平台工程和 LLMOps 能力。

## Copilot 应该做什么

- 理解用户用自然语言描述的研究或分析任务
- 从文档、SOP、schema、runbook 中检索任务相关上下文
- 在调用工具前先形成执行计划
- 查询数据库、检查数据资产状态
- 提出或生成 SQL / pipeline / 代码修改方案
- 只有在用户审批后才执行写代码、建 PR、触发部署等操作
- 检查 GitHub Actions、CI 状态、K8s / Argo CD 状态
- 输出面向用户的分析结论、图表和建议
- 记录 Prompt Version、Tool Trace、Approval 决策和最终结果

## 架构规划

后端采用“平台底座 + 四层智能模块”：

- **平台底座**：`api/`、`db/`、`models/`、`core/`
- **Agent Orchestration Layer**：`agent/`
- **MCP Tool Execution Layer**：`tools/`
- **Knowledge Layer**：`knowledge/`
- **Role-based Prompt Layer**：`prompts/`

V1 只保留一个 Agent，默认服务 `financial_researcher`，但通过 `Task.role_profile` 和 Prompt 路由保留未来扩展 `financial_data_engineer` 的口子。Tool Set 和 Tool Policy 暂不按角色拆分。

## 1. 前端：Agent Workspace

前端不是普通聊天页，而是一个偏产品化的 **Agent Workspace**。

### 核心页面

- **Agent Workspace**
  - 任务输入
  - Role Profile 选择
  - 按角色切换默认任务建议
  - 任务状态列表
  - 待审批操作卡片
  - 右侧结果预览：Markdown Final Summary + 自动生成的 ticker 图表
  - 右侧 Knowledge Evidence：显式展示 `retrieve_docs` 的 query、source documents、chunk score、chunk 内容
  - 最新 Run 快捷入口

- **Run Detail**
  - Run 状态和时间信息
  - User Prompt
  - System Prompt / Prompt Version
  - Tool Call Timeline
  - Knowledge Evidence
  - Approval 信息
  - Final Summary

- **Prompt Registry**
  - `Role Prompts` 和 `Task Templates` 两类 Tab
  - 按角色筛选模板
  - 新增 Prompt Template
  - 编辑并保存 Prompt Version
  - 激活/切换当前版本
  - Workspace 默认任务建议从当前角色的 active `Task Templates` 读取

- **Knowledge Docs**
  - Markdown 文档列表与编辑器
  - 按 `role_profile` 和 `knowledge_scope` 管理知识文档
  - 发布文档后重建检索 chunks
  - RAG Search Test：直接查看 pgvector 召回 chunk、score、source document

- **Data / Pipeline Catalog**
  - 数据集/表元数据
  - Schema、字段解释、freshness、row count、ticker coverage、sample rows 和数据质量摘要
  - 从表详情一键生成面向 Data Engineer 的 Agent 任务
  - 后续扩展 Pipeline 元数据、lineage、SLA 和 pipeline run 状态

- **Ops Status**
  - CI/CD 状态
  - Argo CD 应用状态
  - K8s 工作负载健康状态
  - 关键日志/指标摘要

## 2. 后端：FastAPI 编排层

后端负责：

- 用户任务创建和查询
- Agent Run 生命周期管理
- 工具路由和执行
- Prompt Version 选择与渲染
- Approval 状态处理
- Run / ToolCall / Approval 审计数据持久化
- 数据查询和前端展示 API

### 后端目录规划

- `agent/`: 单 Agent 编排、Agent loop、Run 生命周期推进
- `tools/`: tool registry、共享审批策略、local/MCP tool adapter
- `knowledge/`: 文档切 chunk、DB-backed 检索打分、统一 `retrieve_knowledge` 入口
- `services/catalog_service.py`: Data Catalog 聚合画像服务，API 和 `get_dataset_catalog` tool 复用同一份语义元数据
- `prompts/`: role profile 定义、按角色选择 system prompt / active prompt version

### 核心领域对象

- `Task`: 用户提交的一条需求
  - 包含 `role_profile`，V1 默认 `financial_researcher`
- `AgentRun`: 某个 Task 的一次执行实例
- `ToolCall`: 一次工具调用记录
- `ApprovalRequest`: 一次高风险动作的人审请求
- `PromptTemplate`: 一类可版本化 Prompt 模板，可通过 `prompt_kind` 区分 `role_prompt` 和 `task_template`
- `PromptVersion`: 某个模板的具体版本
- `DatasetMetadata`: 数据集元数据
- `PipelineMetadata`: Pipeline 元数据
- `KnowledgeDocument`: 内置文档平台中的 Markdown 知识源
- `KnowledgeChunk`: 发布后生成的检索切片
- `DatasetCatalog`: 数据资产元数据，包含表说明、owner role、业务域、字段解释和默认时间/实体列；同时作为“人和 Agent 共用”的 catalog 语义层

### 默认审批策略

- 只读文档/上下文检索：自动允许
- 只读平台/数据检查：自动允许
- 代码生成建议：自动允许
- 写代码到分支：需要审批
- 创建 PR：需要审批
- 触发部署/同步：需要审批
- 修改业务表/生产类数据：需要审批

## 3. 数据库：PostgreSQL

PostgreSQL 负责存储产品状态和分析元数据：

- Task 和 AgentRun
- ToolCall Trace 和执行状态
- ApprovalRequest 和审批决策
- PromptTemplate 和 PromptVersion
- 检索上下文引用
- Dataset / Pipeline 元数据
- 生成分析结果的元信息

MVP 阶段 PostgreSQL + pgvector 足够作为主数据库和向量检索层。当前 V1 已在 `knowledge_chunks.embedding` 存储 1536 维 embedding，并用 cosine distance 做 top-k 检索；默认通过 `api-proxy-embedding` 调用 OpenAI-compatible `text-embedding-3-small` 生成向量，如果 provider 不可用则自动回退到本地 `local_hashing / hashing-1536`。

## 4. MCP Tool Execution Layer：MCP / Memex / 自定义 Tool

优先复用 Memex/MCP 思路，而不是一开始重写所有底层工具。

### Agent 和 Tool/MCP 的分层原则

- **Agent 层负责“何时调用、按什么顺序调用、如何解释结果”**
  - 例如先 `query_db` 查本地表，如果没有数据，再调用 `fetch_market_data` 补外部行情
  - 如果动作涉及写代码、建 PR、触发部署，则先创建审批请求

- **Tool / MCP 层负责“如何访问外部系统、如何解析和返回结构化结果”**
  - 例如由 `fetch_market_data` 负责请求 Yahoo Finance 并把日线行情转成标准字段
  - 由 `query_db` 负责执行只读 SQL 并返回 rows / count
  - 由 `check_copilot_k8s_status` 负责对当前 Copilot namespace 做 namespace-scoped 只读自检，并在非集群环境优雅返回 `k8s_unavailable`

当前仓库里 `fetch_market_data` 先实现成后端本地 tool adapter；从架构归属上，它仍然属于 Tool/MCP 侧能力，后续可以平滑外置成独立 MCP server。

### 初始工具类别

- **Docs / Context**
  - 检索 SOP
  - 检索项目/领域文档
  - 检查 workspace context

- **GitHub / CI**
  - 查看 repo 状态
  - 查看 PR
  - 查看 GitHub Actions 状态/日志
  - 审批后创建 PR

- **Platform Ops**
  - 查看 Argo CD app 状态
  - 查看 K8s 资源、日志、事件
  - 查看服务/主机/容器状态

- **Data**
  - 查看表结构
  - 从 Dataset Catalog 读取表业务语义、字段解释、owner、freshness 和 ticker coverage
  - 执行只读 SQL
  - 当本地表缺失某个 ticker 时，联网拉取外部行情数据用于分析
  - 审批后写入受控 pipeline 元数据或 staging 输出

- **Monitoring**
  - 获取 Grafana 相关指标或摘要

## 5. Knowledge Layer

Knowledge Layer 先做轻量抽象和内置文档平台，不急着引入重型向量库或知识图谱。

### V1 范围

- 提供统一知识检索入口，例如 `retrieve_knowledge(query, role_profile, knowledge_scope)`
- 原始知识先存在 `knowledge_documents`，发布后切成 `knowledge_chunks`
- 检索时按 `role_profile` 和可选 `knowledge_scope` 过滤，然后用 pgvector cosine distance 对 chunk embedding 做 top-k 排序
- 返回内容时保留 source document title、chunk index、score、`role_profile`、`knowledge_scope`、`embedding_provider` 和 `embedding_model`
- V1 默认 seed 两类角色各 2 篇示例文档，方便演示“内置文档平台就是 RAG 信息源”
- 在 Workspace 和 Run Detail 显式展示 Knowledge Evidence，证明本次 Agent 调用了哪些知识文档

## 6. Role-based Prompt Layer 和 Agent Workflow

Prompt 管理应该是一等功能，而不是只有硬编码字符串。

### Prompt Registry 要求

- 存储 Prompt Template 和 Prompt Version
- Prompt Template 需要区分 `role_prompt` 和 `task_template`
- 允许为不同任务类型/阶段选择不同版本
- 每个模板可以标记一个 active version
- 每次 AgentRun 要记录实际使用的 Prompt Version
- 持久化渲染后的 System Prompt、关联上下文引用和最终摘要
- 同一个 Agent 根据 `Task.role_profile` 路由不同角色的系统提示词
- 允许每个角色维护自己的可复用 `Task Templates`，减少 Workspace 重复输入长指令

### Role Profile 策略

- `financial_researcher`: V1 默认角色，偏研究分析、结论归纳、证据引用和报告表达
- `financial_data_engineer`: 预留角色，偏 schema/pipeline 诊断、工程约束、变更风险和 runbook 风格输出
- 两种角色暂时共享同一套 Tool Set 和 Tool Policy，只切换 Prompt，不切换工具权限矩阵
- researcher 默认不主动调用 GitHub/CI/K8s 检查；data engineer 默认优先做数据质量和 fallback 验证，只有用户明确要求时才看平台状态

### Agent Workflow 形态

V1 阶段单 Agent + Role-based Prompt + 显式阶段就够用：

1. 理解任务
2. 检索上下文
3. 调用只读工具
4. 如需写操作则创建审批请求
5. 等待审批
6. 继续执行
7. 验证结果
8. 产出 Final Summary

后续 V2/V3 可以升级为 **Planner + Executor + Reviewer/Verifier**。

## 分阶段路线图

## V1：Research-to-Deploy MVP

### 目标

交付一条端到端 demo：用户提交研究/数据任务，Agent 调用文档、数据库、GitHub、CI/CD、部署状态工具，在可控审批机制下完成任务并输出结果。

### V1 范围

- React Agent Workspace
  - 任务输入
  - 工具调用时间线
  - 审批 UI
  - 最终总结和简单图表

- FastAPI 后端
  - Task / Run API
  - ToolCall 记录
  - Approval 处理
  - Prompt Registry CRUD
  - 前端结果查询 API

- PostgreSQL Schema
  - tasks
  - agent_runs
  - tool_calls
  - approvals
  - prompt templates / versions
  - 基础 dataset / pipeline metadata

- Memex / MCP / 工具集成
  - 文档/SOP 检索
  - GitHub / GitHub Actions 状态
  - Argo CD / K8s 只读状态
  - Postgres 只读查询

- 金融 demo 场景
  - 日度价格 / return / PnL
  - SQL 数据查询
  - 图表展示
  - 平台状态检查和最终分析总结

### V1 验收标准

- 用户可以从前端提交任务并启动 Run
- 用户可以在创建任务时选择 Role Profile，默认 `financial_researcher`
- 后端能记录 Run 状态和 ToolCall Trace
- 文档/SOP 检索可以通过 mock 或 MCP 返回结果
- 至少有一次数据库查询会出现在 run trace 和 final summary 中
- 当本地价格表没有目标 ticker 时，Agent 能回退调用 `fetch_market_data` 拉取外部行情并完成总结
- 至少有一次 GitHub/CI 或 K8s 状态检查可以出现在 trace 中
- 写操作会被审批机制阻断
- Run 页面能看到使用的 Prompt Version、User Prompt、System Prompt、Tool Timeline、Final Summary
- Docker Compose 可以在 Tailscale IP 上拉起前端、后端、Postgres；后端启动时 migration 和 demo seed 自动执行完成

## V2：更强的数据和平台自动化

### 目标

从 MVP 扩展成更完整的平台，让 Agent 能基于数据资产、pipeline 元数据和平台状态做更强的推理与操作。

### V2 范围

- ✅ Dataset Catalog 页面和 shared semantic layer（`dataset_catalog` + `/catalog` API + `get_dataset_catalog`）已实现
- 增加 Pipeline Catalog / Lineage / Pipeline Run Status 页面和后端元数据表
- ✅ schema introspection 和字段级元数据展示已实现（`describe_table` + `dataset_catalog.field_descriptions`）
- ✅ 数据质量检查和 freshness 检查（`check_data_freshness`、`get_missing_dates`、`detect_price_anomalies`、`compare_tickers` 已实现）
- 增加受控写入 staging 表或生成 pipeline 配置的能力
- ✅ 行情拉取结果落库：`backfill_market_data` 工具调用 Yahoo Finance 拉取数据，审批后批量写回 `demo_prices`，支持幂等（ON CONFLICT DO NOTHING）
- 增加 Argo CD / K8s / Grafana 状态聚合和异常摘要
- 增加失败诊断和 rollback 建议
- 把 Agent 编排升级成多阶段 Planner / Executor / Reviewer
- ✅ 从“直接文档检索”升级到 pgvector RAG + OpenAI-compatible embedding provider 已实现
- ✅ Prompt Eval Benchmark 已实现（见上方 MVP 状态）；RAG hit relevance benchmark 和回归对比后续可在此基础上扩展
- 优化 Run 可视化和 artifact 链接

### V2 验收标准

- 用户可以在 UI 查看数据集、schema、pipeline 元数据
- Agent 能诊断至少一个 CI/部署/运行时失败场景
- Agent 能在审批后生成或更新一个受控 pipeline artifact
- RAG 检索能比固定文档查找提供更好的任务上下文

## V3：作品集级 LLMOps、评测与治理

### 目标

把项目打磨成更完整的 AI Engineering portfolio 项目，强化可观测性、Prompt 评测、治理、安全和演示文档。

### V3 范围

- Prompt / Agent 可观测性
  - 使用的 prompt version
  - 检索上下文
  - 工具轨迹
  - 延迟和错误分类
  - 审批审计记录

- Prompt 评测
  - 固定 benchmark task 集
  - 离线 replay / regression 对比
  - prompt version 对比
  - 成功/失败标注
  - RAG hit relevance / source citation quality 对比

- 测试工程化
  - pytest 覆盖 Agent loop、RAG retrieval、Data Catalog service、approval resume
  - Playwright 覆盖 Workspace、Run Detail、Knowledge Docs、Data Catalog 主流程
  - deterministic mock LLM provider 支撑稳定 E2E 和回归测试
  - CI 中执行前后端测试和 build

- 治理与安全
  - RBAC / action scope
  - 危险工具分级
  - `query_db` 已有表白名单和危险 SQL 拦截；后续补字段级白名单、SQL AST parser 校验和可配置 action scope
  - 写操作/部署操作强制审批
  - 审计日志
  - 禁止 repo 内提交 secrets

- 作品集包装
  - 架构图
  - 系统设计文档
  - 演示脚本
  - JD mapping 文档
  - 可直接写进简历的项目 bullet

### V3 验收标准

- Run 可回放、可审计
- Prompt 版本可以在固定任务集上对比
- 审批机制和工具安全规则清晰可验证
- 项目文档和 demo 流程适合求职展示

## 第一阶段暂不做什么

- 不一开始就做完整云上生产部署
- 不做一个缺少金融研究叙事的泛化 Agent 平台
- 不在评测闭环和工具治理没补齐前投入重型 fine-tuning / 强化学习实验
- 不允许 MVP 阶段绕过人工审批直接执行高风险写操作

## 实现原则

- 第一版要足够小，能稳定演示，但架构上要能自然扩展到 V2/V3
- 优先做一条强端到端 demo，而不是很多浅层工具拼接
- 能复用 Memex/MCP 思路的地方尽量复用
- 项目叙事始终围绕 AI Engineer 面试关心的能力：全栈 GenAI、Agent/MCP 编排、RAG、LLMOps、数据工程、云原生运维
