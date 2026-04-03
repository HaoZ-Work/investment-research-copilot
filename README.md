# 投资研究 Copilot

这是一个面向 **AI Engineer** 求职作品集的全栈 Agentic AI 项目，目标是做一个“投资研究 + 数据分析 + 平台运维”的智能工作台。

项目当前已经不是只有规划文档，已经具备一条可运行的 MVP 主链路：用户创建研究任务，后端启动 Agent Run，LLM 调用工具查询数据/检索文档，系统记录 Tool Call、Prompt Version、Approval、Final Summary，并在前端展示。

## 当前已实现功能

- **Agent Workspace**
  - 创建研究任务 Task
  - 选择 Role Profile：`financial_researcher` / `financial_data_engineer`
  - 不同 Role Profile 展示不同默认任务建议
  - 一键启动 Agent Run
  - 查看最近任务状态
  - 查看待审批操作
  - 在右侧预览区查看 Final Summary Markdown 报告和按 ticker 拆分的结果图表

- **Run Detail**
  - 查看本次 Run 的状态、开始/结束时间
  - 查看用户输入的 User Prompt
  - 查看本次执行使用的 System Prompt / Prompt Version
  - 查看 Tool Call Timeline
  - 查看 Final Summary
  - 支持从 `task_id` 自动回退找到对应 latest run

- **Prompt Registry**
  - 管理 Prompt Template
  - 查看 Prompt Version
  - 激活某个 Prompt Version
  - Run 会记录实际使用的 Prompt Version

- **后端 Agent 编排**
  - FastAPI 提供 Task / Run / Approval / Prompt / Data / Provider API
  - `AgentOrchestrator` 负责执行 Agent loop
  - 通过 `litellm` 对接当前激活的模型提供方
  - 支持 Gemini / Claude / GPT provider 切换
  - 自动记录每次工具调用 ToolCall
  - 只读工具直接执行，写操作工具进入人工审批

- **工具能力**
  - `query_db`: 对 `demo_prices` 表执行只读 SQL 查询
  - `fetch_market_data`: 当本地库里没有对应 ticker 行情时，从 Yahoo Finance 拉取最近日线数据并返回结构化结果
  - `retrieve_docs`: 文档/SOP 检索；未配置 Memex 时返回 mock 结果
  - `check_github_status`: GitHub 状态检查；未配置 token 时返回 mock 结果
  - `check_k8s_status`: K8s 状态检查；未配置 Memex 时返回 mock 结果
  - `write_code` / `create_pr` / `trigger_deploy`: 高风险写操作，默认要求人工审批

- **数据与存储**
  - PostgreSQL 存储 Task、AgentRun、ToolCall、ApprovalRequest、PromptTemplate、PromptVersion、DemoPrice
  - 启动时自动建表
  - `demo_prices` 启动时从 Yahoo Finance 拉取 MSFT/AAPL/GOOGL 真实日线数据入库，returns/PnL 由真实 close 推导，不再随机生成

- **测试**
  - 后端 pytest 覆盖 Task、Approval、MCP Client 关键逻辑
  - 前端 Vitest 有基础 smoke test
  - 前端 `npm run build` 可通过

## 当前技术栈

- **Frontend:** React + TypeScript + Vite + React Query + Recharts + Tailwind CSS
- **Backend:** FastAPI + SQLModel + SQLAlchemy Async + PostgreSQL + litellm
- **Database:** PostgreSQL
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
  - `query_db` 负责真正执行只读 SQL
  - `fetch_market_data` 负责请求外部行情接口并解析返回数据
  - `retrieve_docs` / `check_k8s_status` / `check_github_status` 负责访问对应系统或 mock

当前 `fetch_market_data` 先放在后端本地 tool adapter 里实现，架构归属上属于 **Tool/MCP 层能力**。后续如果要拆成独立 MCP server，可以在不大改 Agent 决策逻辑的前提下迁移。

## Role Profile 和 Prompt 路由

- `Task.role_profile` 决定本次 Run 使用哪个角色提示词
- V1 默认 `financial_researcher`
- 暂时只有一个 `AgentOrchestrator`，不是多 Agent 架构
- Tool Policy 不按角色拆分，仍然是只读工具直接执行、写操作进入审批
- `financial_researcher` 默认聚焦研究报告、收益对比、趋势解释和数据 caveat，不主动检查 GitHub/CI/K8s
- `financial_data_engineer` 默认聚焦数据新鲜度、ticker coverage、schema/fallback 验证和受控修复建议

## 本地启动

### 1. 后端

```bash
cd backend
POETRY_VIRTUALENVS_IN_PROJECT=true poetry install --no-root
POETRY_VIRTUALENVS_IN_PROJECT=true poetry run uvicorn app.main:app --host 100.104.253.32 --port 8010
```

后端会读取 [backend/.env](/home/dtdysh/ai_engineer_project/Project/investment-research-copilot/backend/.env) 中的数据库和模型配置。

### 2. 前端

```bash
cd frontend
npm install
VITE_API_URL=http://100.104.253.32:8010 npm run dev -- --host 100.104.253.32 --port 3001
```

然后访问：

- 前端页面: `http://100.104.253.32:3001`
- 后端健康检查: `http://100.104.253.32:8010/health`

### 3. Docker Compose + Tailscale 启动

当前 [docker-compose.yml](/home/dtdysh/ai_engineer_project/Project/investment-research-copilot/docker-compose.yml) 已经支持绑定到 Tailscale IP，并在后端启动时自动执行 migration + demo seed。

```bash
cd /home/dtdysh/ai_engineer_project/Project/investment-research-copilot
docker-compose up -d --build
```

默认访问地址：

- 前端页面: `http://100.104.253.32:3001`
- 后端健康检查: `http://100.104.253.32:8010/health`
- PostgreSQL: `100.104.253.32:5433`

Compose 启动时后端会按顺序执行：

1. `python scripts/migrate.py`
2. `python scripts/seed_demo_data.py`：从 Yahoo Finance 拉取真实日线行情并刷新 `demo_prices`
3. `uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload`

LLM provider 配置会从宿主机只读挂载到容器内 `/providers/providers.local.json`，默认宿主机路径由 `.env.example` 里的 `LLM_PROVIDERS_FILE_HOST` 控制。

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
  - 管理可版本化的系统提示词
  - 每次 Run 会绑定当时实际启用的 Prompt Version，方便审计和对比

## 路线图

详细规划见 [docs/roadmap.md](/home/dtdysh/ai_engineer_project/Project/investment-research-copilot/docs/roadmap.md)。

## 当前已知限制

- `retrieve_docs` 和 `check_k8s_status` 在未配置 Memex MCP 时会返回 mock
- `check_github_status` 在未配置 `GITHUB_TOKEN` 时会返回 mock
- 如果 Docker 环境里没有正确挂载 provider 配置文件，Agent LLM 调用会失败；当前 compose 默认从宿主机 `LLM_PROVIDERS_FILE_HOST` 只读挂载
- `fetch_market_data` 目前是只读拉取并返回给 Agent 总结，暂时不会自动写回 `demo_prices`
- 目前 Tool Approval 已有后端模型和 UI，但“审批通过后自动续跑写操作”的产品闭环还可以继续加强
- 前端 Run Detail 目前展示的是一次 Run 的执行结果，还没有做完整对话消息轨迹回放
- Workspace 右侧结果图表会按 ticker 分开渲染；如果 SQL 返回多 ticker 混合行，会拆成多个单 ticker 图表，避免跨 ticker 锯齿连线
- README 和 compose 中的 Tailscale IP 默认是当前机器 `100.104.253.32`，换机器后需要用 `tailscale ip -4` 更新 `TAILSCALE_HOST_IP`
