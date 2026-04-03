# Investment Research Copilot

This repository is a portfolio project for my transition into **AI Engineer** roles.

The goal is to build a full-stack **Agentic AI platform for investment research and analytics operations**, combining:

- a business-facing web workspace for research and data tasks
- an agent orchestration backend
- a PostgreSQL-backed data and metadata layer
- MCP-based tool integrations for GitHub, CI/CD, Argo CD, Kubernetes, Grafana, databases, and documentation systems
- versioned prompt management and human approval gates for high-risk actions

## Product Vision

The project follows the **Investment Research / Analytics Copilot** direction:

- Users describe a research, data, or deployment task in natural language.
- The agent retrieves relevant context from documentation and SOPs.
- The agent plans the workflow, calls MCP tools, and proposes code/data/pipeline changes.
- Human approval is required before code write, PR creation, deployment, or business-data mutation.
- The system tracks tool calls, prompt versions, run status, CI/CD results, deployment state, and final analytics outputs.

This is intended to demonstrate capabilities that are commonly expected in AI Engineer roles, especially:

- full-stack GenAI application development
- AI agent and MCP integration
- RAG / enterprise context grounding
- prompt management and LLMOps thinking
- data pipelines, SQL, and analytics visualization
- Kubernetes / Argo CD / observability integration
- production-oriented backend engineering and testing

## Planned Technical Stack

- **Backend:** FastAPI
- **Frontend:** React + TypeScript
- **Database:** PostgreSQL
- **Agent / Tool Layer:** MCP, Memex-based tools, GitHub, GitHub Actions, Argo CD, Kubernetes, Grafana, database tools, docs tools
- **Deployment:** local Docker Compose first, plus a lightweight K8s / Argo CD demo environment
- **Prompt Governance:** versioned prompt registry, run logs, approval tracking, and prompt-to-task mapping

## Roadmap

The full implementation roadmap is documented here:

- [docs/roadmap.md](docs/roadmap.md)

## Current Status

This repository currently stores the project plan and roadmap only. Implementation will be added incrementally in later phases.
