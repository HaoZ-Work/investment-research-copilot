import type { ToolCall } from '../types'
import StatusBadge from './StatusBadge'

interface Props {
  toolCalls: ToolCall[]
}

const TOOL_COLOR: Record<string, string> = {
  retrieve_docs: 'border-green-600',
  query_db: 'border-green-600',
  check_copilot_k8s_status: 'border-green-600',
  check_github_status: 'border-green-600',
  check_k8s_status: 'border-green-600',
  write_code: 'border-orange-500',
  create_pr: 'border-orange-500',
  trigger_deploy: 'border-red-500',
}

export default function ToolTimeline({ toolCalls }: Props) {
  if (toolCalls.length === 0) {
    return <p className="text-gray-500 text-sm">No tool calls recorded yet.</p>
  }

  return (
    <div className="space-y-3">
      {toolCalls.map((tc) => (
        <div
          key={tc.id}
          className={`bg-gray-800 border-l-4 ${TOOL_COLOR[tc.tool_name] ?? 'border-gray-600'} rounded-r p-3`}
        >
          <div className="flex items-center justify-between mb-1">
            <span className="font-mono text-sm text-white">{tc.tool_name}</span>
            <StatusBadge status={tc.status} />
          </div>
          <div className="text-xs text-gray-400 font-mono mb-1">
            Input: {JSON.stringify(tc.input, null, 0)}
          </div>
          {tc.output && (
            <details className="mt-1">
              <summary className="text-xs text-gray-500 cursor-pointer">Output</summary>
              <pre className="text-xs text-gray-300 mt-1 overflow-auto max-h-40 bg-gray-900 p-2 rounded">
                {JSON.stringify(tc.output, null, 2)}
              </pre>
            </details>
          )}
          <div className="text-xs text-gray-600 mt-1">
            {new Date(tc.started_at).toLocaleTimeString()}
            {tc.ended_at && ` → ${new Date(tc.ended_at).toLocaleTimeString()}`}
          </div>
        </div>
      ))}
    </div>
  )
}
