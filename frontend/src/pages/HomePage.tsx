import { useState } from 'react'
import { Link } from 'react-router-dom'
import {
  ArrowRight,
  BookOpenCheck,
  Boxes,
  ChevronDown,
  ClipboardCheck,
  DatabaseZap,
  GitBranch,
  Sparkles,
  TerminalSquare,
  Workflow,
} from 'lucide-react'

const HERO_METRICS = [
  { value: '1 Agent', label: 'Role-based prompt routing' },
  { value: '22 Tools', label: 'DB, RAG, approval, K8s, GitHub' },
  { value: 'pgvector RAG', label: 'Knowledge evidence with citations' },
  { value: 'Human-in-loop', label: 'Controlled write approvals + audit trail' },
]

const CAPABILITIES = [
  {
    icon: Sparkles,
    title: 'Agentic Research Workspace',
    summary:
      'Turn natural-language requests into multi-step tool execution, then produce Markdown summaries and charted market results for financial research workflows.',
    bullets: [
      'Single Agent with financial_researcher / financial_data_engineer role prompts',
      'Task templates reduce repeated manual instructions',
      'Final Summary, Tool Timeline, and run-level traceability',
    ],
    to: '/workspace',
    cta: 'Open Workspace',
  },
  {
    icon: BookOpenCheck,
    title: 'Built-in Knowledge Docs + RAG',
    summary:
      'Manage internal Markdown SOPs, data dictionaries, and report templates, then publish them into pgvector chunks for role-aware retrieval.',
    bullets: [
      'OpenAI-compatible embeddings + pgvector vector search',
      'Knowledge Evidence explicitly shows retrieved source chunks and scores',
      'Role and knowledge_scope filters keep context aligned with the task',
    ],
    to: '/knowledge',
    cta: 'Browse Knowledge Docs',
  },
  {
    icon: DatabaseZap,
    title: 'Shared Data Catalog Semantic Layer',
    summary:
      'Expose schema, field descriptions, freshness, ticker coverage, sample rows, and data quality summaries to both humans and the Agent.',
    bullets: [
      'Data Catalog page for analysts and engineers',
      'get_dataset_catalog tool lets the Agent reason over business metadata',
      'One-click Ask Agent pre-fills a dataset audit task',
    ],
    to: '/catalog',
    cta: 'Explore Data Catalog',
  },
  {
    icon: Boxes,
    title: 'MCP-style Tool Execution Layer',
    summary:
      'A controlled tool registry separates Agent planning from concrete execution, so new enterprise systems can be plugged in without rewriting orchestration logic.',
    bullets: [
      'Read tools execute directly; write tools always enter approval',
      'Database CRUD, market data, document retrieval, GitHub, and Kubernetes tools',
      'WriteToolError + ApprovalRequest create an auditable safety boundary',
    ],
    to: '/workspace',
    cta: 'Try a Tool-Driven Task',
  },
  {
    icon: TerminalSquare,
    title: 'Local k3s Copilot Self-Check',
    summary:
      'Demonstrate that the Agent can connect to real ops tooling by inspecting its own Kubernetes namespace and summarizing pod/service/PVC/event health.',
    bullets: [
      'Namespace-scoped read-only K8s access',
      'Graceful k8s_unavailable fallback outside cluster runtime',
      'Designed as a concrete example of enterprise tool integration',
    ],
    to: '/workspace',
    cta: 'Run Data Engineer Self-Check',
  },
  {
    icon: GitBranch,
    title: 'Prompt Governance and Versioning',
    summary:
      'Maintain role prompts and reusable task templates as versioned assets, activate the best variant, and bind each run to the exact prompt version used.',
    bullets: [
      'Role Prompts and Task Templates managed separately',
      'Save & Activate flow for prompt iteration',
      'Run records rendered prompt and prompt_version_id for audit and replay',
    ],
    to: '/prompts',
    cta: 'Manage Prompts',
  },
]

const ARCHITECTURE_FLOW = [
  {
    icon: Sparkles,
    title: '1. User Task',
    text: 'A financial researcher or data engineer submits a natural-language task and chooses a role profile.',
  },
  {
    icon: Workflow,
    title: '2. Agent Orchestration',
    text: 'One Agent loads the active role prompt, plans the next step, and loops through LLM tool calls with run-level state persisted.',
  },
  {
    icon: Boxes,
    title: '3. Tool Execution + Approval',
    text: 'Read tools execute immediately; write tools are blocked by ApprovalRequest and only continue after a human decision.',
  },
  {
    icon: DatabaseZap,
    title: '4. Data + RAG + Ops Context',
    text: 'The Agent can query PostgreSQL, retrieve pgvector Knowledge Docs chunks, inspect Data Catalog semantics, and run local k3s self-check tools.',
  },
  {
    icon: ClipboardCheck,
    title: '5. Auditable Output',
    text: 'The UI shows Final Summary, Knowledge Evidence, Tool Timeline, prompt version, and approval decisions for post-run review.',
  },
]

const SEQUENCE_PARTICIPANTS = [
  { key: 'ui', label: 'Frontend UI', x: 120 },
  { key: 'agent', label: 'Agent Orchestrator', x: 330 },
  { key: 'tools', label: 'MCP Tool Layer', x: 540 },
  { key: 'knowledge', label: 'Knowledge + Prompt', x: 750 },
  { key: 'data', label: 'Postgres + K8s', x: 960 },
]

const SEQUENCE_MESSAGES = [
  {
    step: '01',
    from: 'ui',
    to: 'agent',
    label: 'Create Task + AgentRun with role_profile',
  },
  {
    step: '02',
    from: 'agent',
    to: 'knowledge',
    label: 'resolve_prompt_for_role(role_profile)',
  },
  {
    step: '03',
    from: 'knowledge',
    to: 'agent',
    label: 'Return system_prompt + prompt_version_id',
    dashed: true,
  },
  {
    step: '04',
    from: 'agent',
    to: 'tools',
    label: 'LLM chooses tool_call, call_tool via TOOL_REGISTRY',
  },
  {
    step: '05',
    from: 'tools',
    to: 'data',
    label: '[Optional branch] query_db / get_dataset_catalog / check_copilot_k8s_status',
  },
  {
    step: '06',
    from: 'data',
    to: 'tools',
    label: 'Return rows, schema/freshness metadata, or K8s health',
    dashed: true,
  },
  {
    step: '07',
    from: 'tools',
    to: 'knowledge',
    label: '[Optional branch] retrieve_docs(query, role_profile, scope)',
  },
  {
    step: '08',
    from: 'knowledge',
    to: 'tools',
    label: 'Return pgvector chunks + sources + scores',
    dashed: true,
  },
  {
    step: '09',
    from: 'tools',
    to: 'agent',
    label: 'Return tool output or ApprovalRequest / WriteToolError',
    dashed: true,
  },
  {
    step: '10',
    from: 'agent',
    to: 'data',
    label: 'Incrementally persist ToolCalls/Approvals/Prompt Version; write Final Summary on completion',
  },
  {
    step: '11',
    from: 'data',
    to: 'agent',
    label: 'Confirm persisted run state and final_summary',
    dashed: true,
  },
  {
    step: '12',
    from: 'ui',
    to: 'agent',
    label: 'Poll GET /runs/:id and /runs/:id/tool-calls',
  },
  {
    step: '13',
    from: 'agent',
    to: 'ui',
    label: 'Return run status, Final Summary, Tool Timeline, and Knowledge Evidence',
    dashed: true,
  },
]

export default function HomePage() {
  const [showDetailedArchitecture, setShowDetailedArchitecture] = useState(false)
  const sequenceStartY = 120
  const sequenceStepGap = 54
  const sequenceHeight = sequenceStartY + (SEQUENCE_MESSAGES.length - 1) * sequenceStepGap + 90

  return (
    <div className="max-w-7xl mx-auto px-6 py-10 space-y-10">
      <section className="relative overflow-hidden rounded-2xl border border-gray-800 bg-gradient-to-br from-gray-900 via-gray-900 to-blue-950/30 p-8 md:p-10">
        <div className="absolute inset-0 bg-[radial-gradient(circle_at_top_right,_rgba(37,99,235,0.18),transparent_35%)]" />
        <div className="relative max-w-4xl">
          <p className="inline-flex items-center gap-2 rounded-full border border-blue-500/30 bg-blue-500/10 px-3 py-1 text-xs font-medium text-blue-200">
            <Sparkles size={14} />
            AI Engineer portfolio project for investment research and data engineering
          </p>
          <h1 className="mt-6 max-w-3xl text-4xl font-semibold tracking-tight text-white md:text-5xl">
            An agentic copilot that turns financial research, RAG, and data-platform tools into one audited workflow.
          </h1>
          <p className="mt-5 max-w-3xl text-sm leading-7 text-gray-300 md:text-base">
            Designed around the Allianz AI Engineer JD: full-stack GenAI application delivery,
            role-based prompt governance, pgvector RAG, MCP-style tool orchestration,
            controlled write approvals, and cloud-native self-check on local k3s.
          </p>

          <div className="mt-8 flex flex-wrap gap-3">
            <Link
              to="/workspace"
              className="inline-flex items-center gap-2 rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white transition hover:bg-blue-500"
            >
              Launch Workspace
              <ArrowRight size={16} />
            </Link>
            <Link
              to="/knowledge"
              className="inline-flex items-center gap-2 rounded-lg border border-gray-700 bg-gray-900/70 px-5 py-3 text-sm font-semibold text-gray-100 transition hover:border-gray-500 hover:bg-gray-800"
            >
              Review RAG Knowledge
            </Link>
          </div>
        </div>
      </section>

      <section className="grid grid-cols-1 gap-3 md:grid-cols-2 xl:grid-cols-4">
        {HERO_METRICS.map(metric => (
          <div key={metric.label} className="rounded-xl border border-gray-800 bg-gray-900 p-4">
            <p className="text-2xl font-semibold text-white">{metric.value}</p>
            <p className="mt-2 text-xs uppercase tracking-wide text-gray-500">{metric.label}</p>
          </div>
        ))}
      </section>

      <section>
        <div className="mb-5 flex items-end justify-between gap-4">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.25em] text-blue-300">
              Product Capabilities
            </p>
            <h2 className="mt-2 text-2xl font-semibold text-white">
              What this Copilot demonstrates
            </h2>
          </div>
        </div>

        <div className="grid grid-cols-1 gap-5 lg:grid-cols-2">
          {CAPABILITIES.map(card => {
            const Icon = card.icon
            return (
              <article
                key={card.title}
                className="rounded-2xl border border-gray-800 bg-gray-900 p-6"
              >
                <div className="flex items-start justify-between gap-4">
                  <div className="flex items-center gap-3">
                    <div className="rounded-xl border border-blue-500/20 bg-blue-500/10 p-2 text-blue-300">
                      <Icon size={22} />
                    </div>
                    <h3 className="text-lg font-semibold text-white">{card.title}</h3>
                  </div>
                </div>
                <p className="mt-4 text-sm leading-6 text-gray-300">{card.summary}</p>
                <ul className="mt-4 space-y-2 text-sm text-gray-400">
                  {card.bullets.map(item => (
                    <li key={item} className="flex gap-2">
                      <span className="mt-2 h-1.5 w-1.5 rounded-full bg-blue-400" />
                      <span>{item}</span>
                    </li>
                  ))}
                </ul>
                <Link
                  to={card.to}
                  className="mt-5 inline-flex items-center gap-2 text-sm font-semibold text-blue-300 hover:text-blue-200"
                >
                  {card.cta}
                  <ArrowRight size={14} />
                </Link>
              </article>
            )
          })}
        </div>
      </section>

      <section className="rounded-2xl border border-gray-800 bg-gray-900 p-6">
        <div className="flex flex-col gap-4 md:flex-row md:items-start md:justify-between">
          <div>
            <p className="text-xs font-semibold uppercase tracking-[0.25em] text-blue-300">
              Architecture Flow
            </p>
            <h2 className="mt-2 text-2xl font-semibold text-white">
              How one task moves through the system
            </h2>
          </div>
          <button
            type="button"
            onClick={() => setShowDetailedArchitecture(prev => !prev)}
            className="inline-flex items-center gap-2 self-start rounded-lg border border-gray-700 bg-gray-800 px-4 py-2 text-sm font-semibold text-white transition hover:border-gray-500 hover:bg-gray-700"
          >
            {showDetailedArchitecture ? 'Hide Detailed Architecture' : 'Show Detailed Architecture'}
            <ChevronDown
              size={16}
              className={`transition-transform ${showDetailedArchitecture ? 'rotate-180' : ''}`}
            />
          </button>
        </div>
        <div className="mt-6 grid grid-cols-1 gap-4 lg:grid-cols-5">
          {ARCHITECTURE_FLOW.map((item, index) => {
            const Icon = item.icon
            return (
              <div
                key={item.title}
                className="relative rounded-xl border border-gray-800 bg-gray-950/40 p-5"
              >
                <div className="flex items-center gap-3">
                  <Icon size={18} className="text-blue-300" />
                  <h3 className="text-sm font-semibold text-white">{item.title}</h3>
                </div>
                <p className="mt-3 text-sm leading-6 text-gray-400">{item.text}</p>
                {index < ARCHITECTURE_FLOW.length - 1 && (
                  <div className="hidden lg:block absolute -right-3 top-1/2 h-px w-6 bg-blue-500/40" />
                )}
              </div>
            )
          })}
        </div>

        {showDetailedArchitecture && (
          <div className="mt-6 rounded-2xl border border-gray-800 bg-gray-950/40 p-5">
            <div className="overflow-x-auto">
              <svg
                viewBox={`0 0 1080 ${sequenceHeight}`}
                className="min-w-[980px] w-full"
                role="img"
                aria-label="Detailed architecture sequence diagram"
              >
                <defs>
                  <marker
                    id="sequence-arrow"
                    markerWidth="10"
                    markerHeight="10"
                    refX="8"
                    refY="5"
                    orient="auto"
                    markerUnits="strokeWidth"
                  >
                    <path d="M 0 0 L 10 5 L 0 10 z" fill="#60a5fa" />
                  </marker>
                </defs>

                {SEQUENCE_PARTICIPANTS.map(participant => (
                  <g key={participant.key}>
                    <rect
                      x={participant.x - 88}
                      y="24"
                      width="176"
                      height="46"
                      rx="20"
                      fill="#0f172a"
                      stroke="#1d4ed8"
                      strokeOpacity="0.45"
                    />
                    <text
                      x={participant.x}
                      y="52"
                      textAnchor="middle"
                      fill="#dbeafe"
                      fontSize="12"
                      fontWeight="700"
                      letterSpacing="0.12em"
                    >
                      {participant.label}
                    </text>
                    <line
                      x1={participant.x}
                      y1="82"
                      x2={participant.x}
                      y2={sequenceHeight - 40}
                      stroke="#1f2937"
                      strokeDasharray="5 5"
                    />
                  </g>
                ))}

                {SEQUENCE_MESSAGES.map((message, index) => {
                  const fromX = SEQUENCE_PARTICIPANTS.find(item => item.key === message.from)?.x ?? 0
                  const toX = SEQUENCE_PARTICIPANTS.find(item => item.key === message.to)?.x ?? 0
                  const y = sequenceStartY + index * sequenceStepGap
                  const labelX = (fromX + toX) / 2
                  const labelY = y - 12
                  const lineStart = fromX + (fromX < toX ? 10 : -10)
                  const lineEnd = toX + (fromX < toX ? -14 : 14)

                  return (
                    <g key={message.step}>
                      <rect
                        x={Math.min(fromX, toX) + Math.abs(toX - fromX) / 2 - 170}
                        y={y - 32}
                        width="340"
                        height="24"
                        rx="8"
                        fill="#020617"
                        opacity="0.9"
                      />
                      <text
                        x={Math.min(fromX, toX) + Math.abs(toX - fromX) / 2 - 156}
                        y={labelY}
                        fill="#60a5fa"
                        fontSize="11"
                        fontWeight="700"
                        letterSpacing="0.08em"
                      >
                        {message.step}
                      </text>
                      <text
                        x={labelX - 126}
                        y={labelY}
                        fill="#e5e7eb"
                        fontSize="12"
                        fontWeight="500"
                      >
                        {message.label}
                      </text>
                      <line
                        x1={lineStart}
                        y1={y}
                        x2={lineEnd}
                        y2={y}
                        stroke={message.dashed ? '#38bdf8' : '#60a5fa'}
                        strokeWidth="2"
                        strokeDasharray={message.dashed ? '7 5' : undefined}
                        markerEnd="url(#sequence-arrow)"
                      />
                      <circle cx={fromX} cy={y} r="4" fill="#1d4ed8" />
                      <circle cx={toX} cy={y} r="4" fill="#60a5fa" />
                    </g>
                  )
                })}
              </svg>
            </div>
            <p className="mt-4 text-xs leading-5 text-gray-500">
              Solid arrows are requests / tool invocations; dashed arrows are tool results or final responses.
              Time flows from top to bottom, each vertical lifeline represents one runtime layer, and
              steps marked `[Optional branch]` depend on which tool the LLM chooses in that iteration.
            </p>
          </div>
        )}
      </section>
    </div>
  )
}
