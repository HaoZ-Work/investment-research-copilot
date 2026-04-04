import { useState } from 'react'
import { useMutation, useQuery, useQueryClient } from '@tanstack/react-query'
import {
  BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer,
} from 'recharts'
import {
  createEvalRun,
  getEvalRun,
  listBenchmarkTasks,
  listEvalRuns,
  listPromptTemplates,
} from '../api/client'
import type { EvalRun, EvalRunItem } from '../types'

// ---------------------------------------------------------------------------
// Helpers
// ---------------------------------------------------------------------------

function pct(v: number | null | undefined): string {
  if (v == null) return '—'
  return `${Math.round(v * 100)}%`
}

function num(v: number | null | undefined): string {
  return v == null ? '—' : String(v)
}

function statusBadge(status: string) {
  const colors: Record<string, string> = {
    pending: 'bg-gray-700 text-gray-300',
    running: 'bg-yellow-900 text-yellow-300',
    completed: 'bg-green-900 text-green-300',
    failed: 'bg-red-900 text-red-300',
  }
  return (
    <span className={`inline-block text-xs px-2 py-0.5 rounded ${colors[status] ?? 'bg-gray-700 text-gray-300'}`}>
      {status}
    </span>
  )
}

// ---------------------------------------------------------------------------
// Chart data builder
// ---------------------------------------------------------------------------

function buildChartData(
  run: EvalRun,
  versionLabels: Record<string, string>,
) {
  const taskTitles = [...new Set(
    run.items.map(i => i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8))
  )]

  const vA = run.version_a_id
  const vB = run.version_b_id
  const labelA = versionLabels[vA] ?? 'Version A'
  const labelB = versionLabels[vB] ?? 'Version B'

  return {
    labelA,
    labelB,
    successRateData: taskTitles.map(title => {
      const itemA = run.items.find(i =>
        (i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8)) === title &&
        i.prompt_version_id === vA
      )
      const itemB = run.items.find(i =>
        (i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8)) === title &&
        i.prompt_version_id === vB
      )
      return {
        task: title.length > 14 ? title.slice(0, 14) + '…' : title,
        [labelA]: itemA?.tool_success_rate != null ? Math.round(itemA.tool_success_rate * 100) : null,
        [labelB]: itemB?.tool_success_rate != null ? Math.round(itemB.tool_success_rate * 100) : null,
      }
    }),
    toolCountData: taskTitles.map(title => {
      const itemA = run.items.find(i =>
        (i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8)) === title &&
        i.prompt_version_id === vA
      )
      const itemB = run.items.find(i =>
        (i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8)) === title &&
        i.prompt_version_id === vB
      )
      return {
        task: title.length > 14 ? title.slice(0, 14) + '…' : title,
        [labelA]: itemA?.tool_call_count ?? null,
        [labelB]: itemB?.tool_call_count ?? null,
      }
    }),
  }
}

// ---------------------------------------------------------------------------
// Comparison table row
// ---------------------------------------------------------------------------

function ItemCell({ item }: { item: EvalRunItem | undefined }) {
  if (!item) return <td className="px-3 py-3 text-gray-600 text-xs">—</td>
  if (item.status === 'pending' || item.status === 'running') {
    return (
      <td className="px-3 py-3">
        <span className="text-yellow-400 text-xs animate-pulse">
          {item.status === 'running' ? 'running…' : 'pending'}
        </span>
      </td>
    )
  }
  if (item.status === 'failed') {
    return (
      <td className="px-3 py-3 text-red-400 text-xs">
        ❌ {item.error ? item.error.slice(0, 40) : 'failed'}
      </td>
    )
  }
  return (
    <td className="px-3 py-3">
      <div className="flex flex-col gap-0.5">
        <span className="text-green-400 text-xs font-medium">
          {item.task_completed ? '✅' : '⚠️'} {item.task_completed ? 'done' : 'incomplete'}
        </span>
        <span className="text-gray-400 text-xs">
          {num(item.tool_call_count)} tools · {pct(item.tool_success_rate)} ok
        </span>
        <span className="text-gray-500 text-xs">
          {num(item.final_summary_length)} chars · {item.duration_seconds?.toFixed(1) ?? '—'}s
        </span>
      </div>
    </td>
  )
}

// ---------------------------------------------------------------------------
// EvalRunDetail
// ---------------------------------------------------------------------------

function EvalRunDetail({ evalRunId, versionLabels }: {
  evalRunId: string
  versionLabels: Record<string, string>
}) {
  const { data: run, isLoading } = useQuery({
    queryKey: ['eval-run', evalRunId],
    queryFn: () => getEvalRun(evalRunId),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'pending' || status === 'running' ? 3000 : false
    },
  })

  if (isLoading) return <p className="text-gray-500 text-sm p-4">Loading…</p>
  if (!run) return <p className="text-red-400 text-sm p-4">Failed to load eval run.</p>

  const taskTitles = [...new Set(
    run.items.map(i => i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8))
  )]

  const labelA = versionLabels[run.version_a_id] ?? 'Version A'
  const labelB = versionLabels[run.version_b_id] ?? 'Version B'

  const chart = buildChartData(run, versionLabels)

  return (
    <div className="space-y-6 mt-4">
      <div className="flex items-center gap-3">
        <span className="text-white font-semibold">{run.name}</span>
        {statusBadge(run.status)}
        {run.completed_at && (
          <span className="text-gray-500 text-xs">
            completed {new Date(run.completed_at).toLocaleString()}
          </span>
        )}
      </div>

      {/* Comparison table */}
      <div className="overflow-x-auto rounded-lg border border-gray-700">
        <table className="w-full text-sm">
          <thead className="bg-gray-800">
            <tr>
              <th className="text-left px-3 py-2 text-gray-300 font-medium text-xs">Benchmark Task</th>
              <th className="text-left px-3 py-2 text-blue-300 font-medium text-xs">{labelA}</th>
              <th className="text-left px-3 py-2 text-purple-300 font-medium text-xs">{labelB}</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-gray-800">
            {taskTitles.map(title => {
              const itemA = run.items.find(i =>
                (i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8)) === title &&
                i.prompt_version_id === run.version_a_id
              )
              const itemB = run.items.find(i =>
                (i.benchmark_task_title ?? i.benchmark_task_id.slice(0, 8)) === title &&
                i.prompt_version_id === run.version_b_id
              )
              return (
                <tr key={title} className="bg-gray-900 hover:bg-gray-850">
                  <td className="px-3 py-3 text-gray-200 text-xs font-medium">{title}</td>
                  <ItemCell item={itemA} />
                  <ItemCell item={itemB} />
                </tr>
              )
            })}
          </tbody>
        </table>
      </div>

      {/* Charts — only when at least some items completed */}
      {run.status === 'completed' && (
        <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
          <div className="bg-gray-900 rounded-lg border border-gray-700 p-4">
            <p className="text-gray-400 text-xs mb-3 uppercase tracking-wide">Tool Success Rate (%)</p>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={chart.successRateData} margin={{ top: 4, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="task" tick={{ fontSize: 10, fill: '#9CA3AF' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#9CA3AF' }} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', borderRadius: 6 }}
                  labelStyle={{ color: '#E5E7EB' }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey={chart.labelA} fill="#60A5FA" radius={[3, 3, 0, 0]} />
                <Bar dataKey={chart.labelB} fill="#A78BFA" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>

          <div className="bg-gray-900 rounded-lg border border-gray-700 p-4">
            <p className="text-gray-400 text-xs mb-3 uppercase tracking-wide">Tool Call Count</p>
            <ResponsiveContainer width="100%" height={200}>
              <BarChart data={chart.toolCountData} margin={{ top: 4, right: 16, left: 0, bottom: 4 }}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="task" tick={{ fontSize: 10, fill: '#9CA3AF' }} />
                <YAxis tick={{ fontSize: 10, fill: '#9CA3AF' }} allowDecimals={false} />
                <Tooltip
                  contentStyle={{ backgroundColor: '#1F2937', border: '1px solid #374151', borderRadius: 6 }}
                  labelStyle={{ color: '#E5E7EB' }}
                />
                <Legend wrapperStyle={{ fontSize: 11 }} />
                <Bar dataKey={chart.labelA} fill="#34D399" radius={[3, 3, 0, 0]} />
                <Bar dataKey={chart.labelB} fill="#F59E0B" radius={[3, 3, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      )}
    </div>
  )
}

// ---------------------------------------------------------------------------
// Main EvalPanel
// ---------------------------------------------------------------------------

export default function EvalPanel() {
  const today = new Date().toISOString().slice(0, 10)
  const [evalName, setEvalName] = useState(`eval-${today}`)
  const [versionAId, setVersionAId] = useState('')
  const [versionBId, setVersionBId] = useState('')
  const [selectedRunId, setSelectedRunId] = useState<string | null>(null)
  const qc = useQueryClient()

  // All role prompt versions for the dropdowns
  const { data: roleTemplates = [] } = useQuery({
    queryKey: ['prompt-templates', 'role_prompt', 'all'],
    queryFn: () => listPromptTemplates({ prompt_kind: 'role_prompt' }),
  })

  // Fetch all versions across templates
  const { data: benchmarks = [] } = useQuery({
    queryKey: ['benchmark-tasks'],
    queryFn: listBenchmarkTasks,
  })

  const { data: evalRuns = [], refetch: refetchRuns } = useQuery({
    queryKey: ['eval-runs'],
    queryFn: listEvalRuns,
  })

  const createMutation = useMutation({
    mutationFn: () => createEvalRun({ name: evalName, version_a_id: versionAId, version_b_id: versionBId }),
    onSuccess: async (run) => {
      setSelectedRunId(run.id)
      await qc.invalidateQueries({ queryKey: ['eval-runs'] })
    },
  })

  // Build version options by fetching versions per template
  // For simplicity, show template name + all versions from listPromptTemplates
  // We'll use a flattened label: "Template name (v{n})" from the templates list
  // Since we only have template data here (not versions), we show template names
  // and let user pick by template (selecting its active version implicitly).
  // Actually the eval needs specific version IDs — so we need to show versions.
  // Use a simple query for all versions from all role templates.
  const { data: allVersionOptions = [] } = useQuery({
    queryKey: ['all-role-versions'],
    queryFn: async () => {
      const { getPromptVersions } = await import('../api/client')
      const results = await Promise.all(
        roleTemplates.map(async t => {
          const versions = await getPromptVersions(t.id)
          return versions.map(v => ({
            id: v.id,
            label: `${t.name} · v${v.version}${v.is_active ? ' ★' : ''}`,
            templateName: t.name,
          }))
        })
      )
      return results.flat()
    },
    enabled: roleTemplates.length > 0,
  })

  const versionLabels = Object.fromEntries(
    allVersionOptions.map(v => [v.id, v.label])
  )

  const canRun = evalName.trim() && versionAId && versionBId && versionAId !== versionBId

  return (
    <div className="space-y-6">
      <div>
        <h2 className="text-white font-semibold text-sm">Eval Benchmark</h2>
        <p className="text-xs text-gray-500 mt-1">
          Run {benchmarks.length || 3} fixed benchmark tasks against two prompt versions and compare tool-call metrics.
        </p>
      </div>

      {benchmarks.length === 0 && (
        <div className="bg-yellow-950 border border-yellow-700 rounded-lg p-4 text-yellow-300 text-xs">
          No benchmark tasks found. Run{' '}
          <code className="font-mono">scripts/seed_benchmark_tasks.py</code> to seed them.
        </div>
      )}

      {/* Launch form */}
      <div className="bg-gray-900 rounded-lg border border-gray-700 p-4 space-y-4">
        <h3 className="text-white text-sm font-medium">Run New Benchmark</h3>

        <div className="grid grid-cols-1 md:grid-cols-3 gap-3">
          <div>
            <label className="text-xs text-gray-400 block mb-1">Eval Name</label>
            <input
              value={evalName}
              onChange={e => setEvalName(e.target.value)}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
            />
          </div>

          <div>
            <label className="text-xs text-gray-400 block mb-1">Version A</label>
            <select
              value={versionAId}
              onChange={e => setVersionAId(e.target.value)}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
            >
              <option value="">Select version…</option>
              {allVersionOptions.map(v => (
                <option key={v.id} value={v.id}>{v.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="text-xs text-gray-400 block mb-1">Version B</label>
            <select
              value={versionBId}
              onChange={e => setVersionBId(e.target.value)}
              className="w-full bg-gray-800 border border-gray-600 rounded px-3 py-2 text-white text-sm focus:outline-none focus:border-blue-500"
            >
              <option value="">Select version…</option>
              {allVersionOptions.map(v => (
                <option key={v.id} value={v.id}>{v.label}</option>
              ))}
            </select>
          </div>
        </div>

        {versionAId && versionBId && versionAId === versionBId && (
          <p className="text-yellow-400 text-xs">Version A and B must be different.</p>
        )}

        <div className="flex items-center gap-3">
          <button
            type="button"
            disabled={!canRun || createMutation.isPending || benchmarks.length === 0}
            onClick={() => createMutation.mutate()}
            className="px-4 py-2 bg-blue-600 hover:bg-blue-500 text-white rounded text-sm font-medium disabled:opacity-50"
          >
            {createMutation.isPending ? 'Starting…' : 'Run Benchmark'}
          </button>
          <p className="text-gray-500 text-xs">
            Will run {benchmarks.length} tasks × 2 versions = {benchmarks.length * 2} agent runs
          </p>
        </div>
      </div>

      {/* Past eval runs */}
      <div className="bg-gray-900 rounded-lg border border-gray-700">
        <div className="flex items-center justify-between p-4 border-b border-gray-700">
          <h3 className="text-white text-sm font-medium">Past Eval Runs</h3>
          <button
            type="button"
            onClick={() => refetchRuns()}
            className="text-xs text-gray-400 hover:text-gray-200"
          >
            Refresh
          </button>
        </div>

        {evalRuns.length === 0 ? (
          <p className="p-4 text-gray-500 text-sm">No eval runs yet.</p>
        ) : (
          <div className="divide-y divide-gray-800">
            {evalRuns.map(run => (
              <button
                key={run.id}
                type="button"
                onClick={() => setSelectedRunId(selectedRunId === run.id ? null : run.id)}
                className={`w-full text-left p-4 hover:bg-gray-800 transition-colors ${
                  selectedRunId === run.id ? 'bg-gray-800 border-l-2 border-blue-500' : ''
                }`}
              >
                <div className="flex items-center gap-2">
                  <span className="text-white text-sm">{run.name}</span>
                  {statusBadge(run.status)}
                </div>
                <p className="text-gray-500 text-xs mt-1">
                  {new Date(run.created_at).toLocaleString()}
                  {run.completed_at && ` → ${new Date(run.completed_at).toLocaleString()}`}
                </p>
              </button>
            ))}
          </div>
        )}
      </div>

      {/* Selected run detail */}
      {selectedRunId && (
        <div className="bg-gray-900 rounded-lg border border-gray-700 p-4">
          <EvalRunDetail evalRunId={selectedRunId} versionLabels={versionLabels} />
        </div>
      )}
    </div>
  )
}
