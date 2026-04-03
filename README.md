# 投资研究 Copilot

这是一个面向 **AI Engineer** 求职作品集的全栈 Agentic AI 项目，目标是做一个“投资研究 + 数据分析 + 平台运维”的智能工作台。

项目当前已经不是只有规划文档，已经具备一条可运行的 MVP 主链路：用户创建研究任务，后端启动 Agent Run，LLM 调用工具查询数据/检索文档，系统记录 Tool Call、Prompt Version、Approval、Final Summary，并在前端展示。

## 当前已实现功能

- **Agent Workspace**
  - 创建研究任务 Task
  - 一键启动 Agent Run
  - 查看最近任务状态
  - 查看待审批操作
  - 查看 MSFT/AAPL/GOOGL 示例价格曲线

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
  - 使用 demo price 数据支撑示例分析

- **测试**
  - 后端 pytest 覆盖 Task、Approval、MCP Client 关键逻辑
  - 前端 Vitest 有基础 smoke test
  - 前端 `npm run build` 可通过

## 当前技术栈

- **Frontend:** React + TypeScript + Vite + React Query + Recharts + Tailwind CSS
- **Backend:** FastAPI + SQLModel + SQLAlchemy Async + PostgreSQL + litellm
- **Database:** PostgreSQL
- **Agent / Tool Layer:** 自定义工具封装 + 预留 Memex / MCP 集成入口
- **Prompt Governance:** Prompt Template / Prompt Version / Active Version 管理 + Run 绑定 Prompt Version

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

## 本地启动

### 1. 后端

```bash
cd backend
POETRY_VIRTUALENVS_IN_PROJECT=true poetry install --no-root
POETRY_VIRTUALENVS_IN_PROJECT=true poetry run uvicorn app.main:app --host 100.104.253.32 --port 8010
```

后端会读取 [backend/.env](/home/dtdysh/investment-research-copilot/backend/.env) 中的数据库和模型配置。

### 2. 前端

```bash
cd frontend
npm install
VITE_API_URL=http://100.104.253.32:8010 npm run dev -- --host 100.104.253.32 --port 3001
```

然后访问：

- 前端页面: `http://100.104.253.32:3001`
- 后端健康检查: `http://100.104.253.32:8010/health`

### 3. 可选：Docker Compose

项目保留了 [docker-compose.yml](/home/dtdysh/investment-research-copilot/docker-compose.yml)，但你当前开发方式是直接连已有 PostgreSQL 并本机启动前后端，所以日常可以先不走 Docker。

## 核心业务对象说明

- **Task**
  - 用户提交的一条研究/分析需求
  - 例如“对比 AAPL 和 GOOGL 最近 60 天收益”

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

详细规划见 [docs/roadmap.md](/home/dtdysh/investment-research-copilot/docs/roadmap.md)。

## 当前已知限制

- `retrieve_docs` 和 `check_k8s_status` 在未配置 Memex MCP 时会返回 mock
- `check_github_status` 在未配置 `GITHUB_TOKEN` 时会返回 mock
- `fetch_market_data` 目前是只读拉取并返回给 Agent 总结，暂时不会自动写回 `demo_prices`
- 目前 Tool Approval 已有后端模型和 UI，但“审批通过后自动续跑写操作”的产品闭环还可以继续加强
- 前端 Run Detail 目前展示的是一次 Run 的执行结果，还没有做完整对话消息轨迹回放
- README 中的 Tailscale IP 是当前机器的示例地址，换机器后需要改成新的 `tailscale ip -4`
