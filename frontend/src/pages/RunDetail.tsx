import { useParams } from 'react-router-dom'
import { useQuery } from '@tanstack/react-query'
import { getRun, getRunToolCalls, getTask, listApprovals } from '../api/client'
import KnowledgeEvidence from '../components/KnowledgeEvidence'
import MarkdownRenderer from '../components/MarkdownRenderer'
import StatusBadge from '../components/StatusBadge'
import ToolTimeline from '../components/ToolTimeline'
import ApprovalCard from '../components/ApprovalCard'

export default function RunDetail() {
  const { runId } = useParams<{ runId: string }>()

  const { data: run, isLoading, isError, error } = useQuery({
    queryKey: ['run', runId],
    queryFn: () => getRun(runId!),
    refetchInterval: (query) => {
      const status = query.state.data?.status
      return status === 'running' || status === 'pending' || status === 'awaiting_approval' ? 2000 : false
    },
    enabled: !!runId,
  })

  const resolvedRunId = run?.id
  const taskId = run?.task_id

  const { data: task } = useQuery({
    queryKey: ['task', taskId],
    queryFn: () => getTask(taskId!),
    enabled: !!taskId,
  })

  const { data: toolCalls = [] } = useQuery({
    queryKey: ['tool-calls', resolvedRunId],
    queryFn: () => getRunToolCalls(resolvedRunId!),
    refetchInterval: (query) => {
      const hasToolCalls = (query.state.data?.length ?? 0) > 0
      return run?.status === 'completed' && hasToolCalls ? false : 2000
    },
    enabled: !!resolvedRunId,
  })

  const { data: approvals = [] } = useQuery({
    queryKey: ['approvals-run', resolvedRunId],
    queryFn: () => listApprovals('pending'),
    refetchInterval: 3000,
    select: (data) => data.filter(a => a.run_id === resolvedRunId),
    enabled: !!resolvedRunId,
  })

  if (isLoading) return <div className="p-6 text-gray-400">Loading...</div>

  if (isError) {
    const message = error instanceof Error ? error.message : 'Failed to load run details.'
    return (
      <div className="p-6 text-red-400">
        Failed to load run details: {message}
      </div>
    )
  }

  if (!run) {
    return <div className="p-6 text-gray-400">Run not found.</div>
  }

  return (
    <div className="max-w-4xl mx-auto p-6 space-y-6">
      <div className="bg-gray-900 rounded-lg p-5 border border-gray-700">
        <div className="flex items-center justify-between mb-3">
          <h1 className="text-white font-semibold text-lg">Agent Run</h1>
          <StatusBadge status={run.status} />
        </div>
        <p className="text-gray-500 text-xs font-mono mb-1">ID: {run.id}</p>
        <p className="text-gray-500 text-xs">Started: {new Date(run.created_at).toLocaleString()}</p>
        {run.completed_at && (
          <p className="text-gray-500 text-xs">Completed: {new Date(run.completed_at).toLocaleString()}</p>
        )}
      </div>

      {task && (
        <div className="bg-gray-900 rounded-lg border border-gray-700">
          <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">
            User Prompt
          </h2>
          <div className="p-4 space-y-2">
            <p className="text-white text-sm font-medium">{task.title}</p>
            <p className="text-gray-300 text-sm whitespace-pre-wrap leading-relaxed">
              {task.description}
            </p>
          </div>
        </div>
      )}

      {/* Prompt version */}
      {run.rendered_prompt && (
        <div className="bg-gray-900 rounded-lg border border-gray-700">
          <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">
            System Prompt (version {run.prompt_version_id ?? 'default'})
          </h2>
          <details>
            <summary className="px-4 py-2 text-gray-400 text-xs cursor-pointer hover:text-gray-300">
              Click to expand prompt
            </summary>
            <pre className="px-4 pb-4 text-xs text-gray-300 whitespace-pre-wrap">{run.rendered_prompt}</pre>
          </details>
        </div>
      )}

      {/* Pending approvals */}
      {approvals.length > 0 && (
        <div className="space-y-3">
          <h2 className="text-white font-semibold">Pending Approvals</h2>
          {approvals.map(a => <ApprovalCard key={a.id} approval={a} />)}
        </div>
      )}

      {/* Tool timeline */}
      <div className="bg-gray-900 rounded-lg border border-gray-700">
        <h2 className="text-white font-semibold p-4 border-b border-gray-700 text-sm">
          Tool Call Timeline ({toolCalls.length})
          <span className="text-xs text-gray-500 ml-2 font-normal">
            green = read | orange = write | red = deploy
          </span>
        </h2>
        <div className="p-4">
          <ToolTimeline toolCalls={toolCalls} />
        </div>
      </div>

      <KnowledgeEvidence toolCalls={toolCalls} />

      {/* Final summary */}
      {run.final_summary && (
        <div className="bg-gray-900 rounded-lg border border-green-800">
          <h2 className="text-white font-semibold p-4 border-b border-green-800 text-sm">Final Summary</h2>
          <div className="p-4">
            <MarkdownRenderer content={run.final_summary} />
          </div>
        </div>
      )}

      {run.status === 'running' && (
        <div className="text-center text-blue-400 text-sm animate-pulse">
          Agent is working...
        </div>
      )}
      {run.status === 'awaiting_approval' && (
        <div className="text-center text-yellow-400 text-sm">
          Waiting for human approval on the actions above.
        </div>
      )}
    </div>
  )
}
