import { useEffect, useMemo, useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useLocation, useNavigate } from 'react-router-dom'
import {
  createTask,
  deleteTask,
  getRun,
  getRunToolCalls,
  listApprovals,
  listTaskSuggestions,
  listTasks,
  runTask,
} from '../api/client'
import StatusBadge from '../components/StatusBadge'
import ApprovalCard from '../components/ApprovalCard'
import { PlayCircle, ChevronRight, Trash2 } from 'lucide-react'
import TaskResultPanel from '../components/TaskResultPanel'
import type { RoleProfile } from '../types'

const ROLE_OPTIONS: Array<{ value: RoleProfile; label: string; description: string }> = [
  {
    value: 'financial_researcher',
    label: 'Financial Researcher',
    description: 'Research-oriented analysis and report-style synthesis',
  },
  {
    value: 'financial_data_engineer',
    label: 'Financial Data Engineer',
    description: 'Pipeline, schema, and platform diagnostics oriented prompt',
  },
]

const FALLBACK_TASKS_BY_ROLE: Record<RoleProfile, Array<{ title: string; description: string }>> = {
  financial_researcher: [
    {
      title: 'MSFT 30D investment research memo',
      description:
        'Write a concise Markdown investment memo for MSFT over the past 30 trading days. First retrieve relevant research SOPs, then query demo_prices for MSFT close/returns/PnL, and end with a final summary covering trend observations, return/PnL interpretation, risks, and data caveats. Do not check GitHub, CI, K8s, or deployment status.',
    },
    {
      title: 'AAPL vs GOOGL 60D relative return review',
      description:
        'Compare AAPL and GOOGL over the past 60 trading days. Use retrieve_docs for research methodology context, query demo_prices for both tickers, compare close trends, returns, and PnL behavior, and produce a Markdown summary with relative strength, drawdown-style observations, and recommended follow-up analysis. Do not inspect platform or deployment status.',
    },
  ],
  financial_data_engineer: [
    {
      title: 'demo_prices freshness and ticker coverage audit',
      description:
        'Audit whether demo_prices is fresh and analytically trustworthy. Retrieve relevant data runbooks, run SQL SELECT checks for max(date), row counts, and ticker coverage across MSFT/AAPL/GOOGL, and return a Markdown data-quality summary with findings, caveats, and recommended next actions. Do not inspect GitHub, CI, K8s, or deployment status.',
    },
    {
      title: 'Copilot k3s self-check',
      description:
        'Inspect the local Investment Research Copilot deployment in its fixed Kubernetes namespace. Call check_copilot_k8s_status, then return a concise Markdown incident-style report covering overall status, backend/frontend/postgres pod readiness and restart counts, services, PVC binding, warning events, backend /health reachability, key risks, root-cause hypotheses if any, and recommended next actions.',
    },
  ],
}

export default function AgentWorkspace() {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [roleProfile, setRoleProfile] = useState<RoleProfile>('financial_researcher')
  const [selectedTaskId, setSelectedTaskId] = useState<string | null>(null)

  const navigate = useNavigate()
  const location = useLocation()
  const qc = useQueryClient()

  const { data: tasks = [] } = useQuery({
    queryKey: ['tasks'],
    queryFn: listTasks,
    refetchInterval: 3000,
  })

  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals'],
    queryFn: () => listApprovals('pending'),
    refetchInterval: 3000,
  })

  const { data: taskSuggestions = [], isFetched: taskSuggestionsFetched } = useQuery({
    queryKey: ['task-suggestions', roleProfile],
    queryFn: () => listTaskSuggestions(roleProfile),
  })

  const demoTasks = useMemo(
    () => {
      if (taskSuggestions.length > 0) {
        return taskSuggestions.map(item => ({
          title: item.title,
          description: item.content,
        }))
      }
      if (!taskSuggestionsFetched) {
        return []
      }
      return FALLBACK_TASKS_BY_ROLE[roleProfile]
    },
    [roleProfile, taskSuggestions, taskSuggestionsFetched],
  )

  useEffect(() => {
    if (!selectedTaskId && tasks.length > 0) {
      setSelectedTaskId(tasks[0].id)
    }
  }, [selectedTaskId, tasks])

  useEffect(() => {
    const state = location.state as {
      prefillTask?: {
        roleProfile: RoleProfile
        title: string
        description: string
      }
    } | null
    if (!state?.prefillTask) {
      return
    }
    setRoleProfile(state.prefillTask.roleProfile)
    setTitle(state.prefillTask.title)
    setDescription(state.prefillTask.description)
    navigate('/workspace', { replace: true, state: null })
  }, [location.state, navigate])

  const { data: previewRun } = useQuery({
    queryKey: ['workspace-preview-run', selectedTaskId],
    queryFn: () => getRun(selectedTaskId!),
    enabled: !!selectedTaskId,
    refetchInterval: query => {
      const status = query.state.data?.status
      return status === 'running' || status === 'pending' || status === 'awaiting_approval'
        ? 2000
        : false
    },
  })

  const { data: previewToolCalls = [] } = useQuery({
    queryKey: ['workspace-preview-tool-calls', previewRun?.id],
    queryFn: () => getRunToolCalls(previewRun!.id),
    enabled: !!previewRun?.id,
    refetchInterval: previewRun?.status === 'completed' ? false : 2000,
  })

  const selectedTask = useMemo(
    () => tasks.find(task => task.id === selectedTaskId),
    [selectedTaskId, tasks],
  )

  const deleteMutation = useMutation({
    mutationFn: deleteTask,
    onSuccess: (_, deletedId) => {
      if (selectedTaskId === deletedId) setSelectedTaskId(null)
      qc.invalidateQueries({ queryKey: ['tasks'] })
    },
  })

  const createMutation = useMutation({
    mutationFn: async () => {
      const task = await createTask({
        title,
        description,
        role_profile: roleProfile,
      })
      const run = await runTask(task.id)
      setSelectedTaskId(task.id)
      setTitle('')
      setDescription('')
      qc.invalidateQueries({ queryKey: ['tasks'] })
      return run
    },
  })

  useEffect(() => {
    if (!title && !description) {
      const firstTask = demoTasks[0]
      if (firstTask) {
        setTitle(firstTask.title)
        setDescription(firstTask.description)
      }
    }
  }, [demoTasks, title, description])

  return (
    <div className="max-w-7xl mx-auto p-6 grid grid-cols-1 xl:grid-cols-5 gap-6">
      {/* Left column */}
      <div className="xl:col-span-3 space-y-6">
        {/* Task input */}
        <div className="bg-gray-900 rounded-lg p-5 border border-gray-700">
          <h2 className="text-white font-semibold mb-4">New Research Task</h2>

          <div className="mb-3 flex gap-2 flex-wrap">
            {demoTasks.map(dt => (
              <button
                key={dt.title}
                onClick={() => { setTitle(dt.title); setDescription(dt.description) }}
                className="text-xs px-2 py-1 bg-gray-700 hover:bg-gray-600 text-gray-300 rounded"
              >
                {dt.title}
              </button>
            ))}
          </div>

          <input
            className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm mb-3 focus:outline-none focus:border-blue-500"
            placeholder="Task title..."
            value={title}
            onChange={e => setTitle(e.target.value)}
          />
          <div className="mb-3 grid grid-cols-1 md:grid-cols-2 gap-2">
            {ROLE_OPTIONS.map(role => (
              <button
                key={role.value}
                type="button"
                onClick={() => {
                  setRoleProfile(role.value)
                  setTitle('')
                  setDescription('')
                }}
                className={`text-left rounded border px-3 py-2 transition ${
                  roleProfile === role.value
                    ? 'border-blue-500 bg-blue-500/10'
                    : 'border-gray-700 bg-gray-800 hover:border-gray-500'
                }`}
              >
                <p className="text-sm font-medium text-white">{role.label}</p>
                <p className="text-xs text-gray-500 mt-1">{role.description}</p>
              </button>
            ))}
          </div>
          <textarea
            className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm mb-3 focus:outline-none focus:border-blue-500 resize-none"
            rows={4}
            placeholder="Describe what the agent should research or analyze..."
            value={description}
            onChange={e => setDescription(e.target.value)}
          />
          <button
            onClick={() => createMutation.mutate()}
            disabled={!title || !description || createMutation.isPending}
            className="flex items-center gap-2 px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded text-sm disabled:opacity-50"
          >
            <PlayCircle size={16} />
            {createMutation.isPending ? 'Launching agent...' : 'Run Agent'}
          </button>
        </div>

        {/* Pending approvals */}
        {approvals.length > 0 && (
          <div className="space-y-3">
            <h2 className="text-white font-semibold">Pending Approvals ({approvals.length})</h2>
            {approvals.map(a => <ApprovalCard key={a.id} approval={a} />)}
          </div>
        )}

        {/* Task history */}
        <div className="bg-gray-900 rounded-lg border border-gray-700">
          <h2 className="text-white font-semibold p-4 border-b border-gray-700">Recent Tasks</h2>
          {tasks.length === 0 ? (
            <p className="p-4 text-gray-500 text-sm">No tasks yet. Submit one above.</p>
          ) : (
            <div className="divide-y divide-gray-800">
              {tasks.map(task => (
                <div
                  key={task.id}
                  className={`p-4 flex items-center justify-between cursor-pointer transition ${
                    selectedTaskId === task.id ? 'bg-gray-800' : 'hover:bg-gray-800'
                  }`}
                  onClick={() => setSelectedTaskId(task.id)}
                >
                  <div className="min-w-0">
                    <p className="text-white text-sm font-medium">{task.title}</p>
                    <p className="text-gray-500 text-xs mt-0.5 line-clamp-1">{task.description}</p>
                    <p className="text-gray-600 text-xs mt-1">
                      {task.role_profile.split('_').join(' ')} · {new Date(task.created_at).toLocaleString()}
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <StatusBadge status={task.status} />
                    <button
                      onClick={event => {
                        event.stopPropagation()
                        navigate(`/runs/${task.id}`)
                      }}
                      className="text-gray-400 hover:text-white"
                    >
                      <ChevronRight size={16} />
                    </button>
                    <button
                      onClick={event => {
                        event.stopPropagation()
                        if (confirm(`Delete "${task.title}"?`)) {
                          deleteMutation.mutate(task.id)
                        }
                      }}
                      className="text-gray-600 hover:text-red-400 transition-colors"
                      title="Delete task"
                    >
                      <Trash2 size={14} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right column — task result preview */}
      <div className="xl:col-span-2 space-y-4">
        <TaskResultPanel
          run={previewRun}
          toolCalls={previewToolCalls}
          onOpenRun={runId => navigate(`/runs/${runId}`)}
        />
      </div>
    </div>
  )
}
