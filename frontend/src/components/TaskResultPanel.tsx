import type { AgentRun, DemoPrice, ToolCall } from '../types'
import KnowledgeEvidence from './KnowledgeEvidence'
import MarkdownRenderer from './MarkdownRenderer'
import PriceChart from './PriceChart'
import StatusBadge from './StatusBadge'

interface Props {
  run?: AgentRun
  toolCalls: ToolCall[]
  onOpenRun?: (runId: string) => void
}

function extractChartData(toolCalls: ToolCall[]): Array<{ ticker: string; rows: DemoPrice[] }> {
  for (const toolCall of [...toolCalls].reverse()) {
    const rows = toolCall.output?.rows
    if (!Array.isArray(rows) || rows.length === 0) {
      continue
    }

    const chartRows = rows
      .filter((row): row is DemoPrice => (
        typeof row === 'object'
        && row !== null
        && typeof (row as DemoPrice).date === 'string'
        && typeof (row as DemoPrice).ticker === 'string'
        && typeof (row as DemoPrice).close === 'number'
        && typeof (row as DemoPrice).pnl === 'number'
        && typeof (row as DemoPrice).returns === 'number'
      ))
      .sort((left, right) => left.date.localeCompare(right.date))

    if (chartRows.length > 0) {
      const groupedRows = chartRows.reduce<Record<string, DemoPrice[]>>((acc, row) => {
        acc[row.ticker] = [...(acc[row.ticker] ?? []), row]
        return acc
      }, {})

      return Object.entries(groupedRows).map(([ticker, tickerRows]) => ({
        ticker,
        rows: tickerRows,
      }))
    }
  }

  return []
}

export default function TaskResultPanel({ run, toolCalls, onOpenRun }: Props) {
  const chartPayload = extractChartData(toolCalls)
  const chartTitlePrefix = toolCalls.some(toolCall => toolCall.tool_name === 'fetch_market_data')
    ? 'Generated Market Data Chart'
    : 'Generated SQL Result Chart'

  return (
    <div className="bg-gray-900 rounded-lg p-4 border border-gray-700 space-y-4 min-h-[520px]">
      <div className="flex items-center justify-between gap-3">
        <h2 className="text-white font-semibold">Task Result Preview</h2>
        {run && <StatusBadge status={run.status} />}
      </div>

      {!run && (
        <div className="bg-gray-800/60 border border-dashed border-gray-700 rounded-lg p-6 text-center">
          <p className="text-sm font-medium text-gray-200">No run selected</p>
          <p className="text-xs text-gray-500 mt-2 leading-relaxed">
            Launch a task or select one from Recent Tasks. The generated Markdown summary and chart artifacts will appear here.
          </p>
        </div>
      )}

      {run?.final_summary ? (
        <div className="bg-gray-800 rounded-lg p-4">
          <p className="text-xs text-green-400 font-semibold mb-2">Final Summary</p>
          <div className="max-h-[520px] overflow-auto pr-1">
            <MarkdownRenderer content={run.final_summary} />
          </div>
        </div>
      ) : run ? (
        <div className="bg-gray-800 rounded-lg p-5">
          <p className="text-sm font-medium text-white">
            {run.status === 'running' || run.status === 'pending'
              ? 'Generating report and result artifacts...'
              : run.status === 'awaiting_approval'
                ? 'Waiting for approval before continuing'
                : 'No final summary available'}
          </p>
          <p className="text-xs text-gray-500 mt-2 leading-relaxed">
            {run.status === 'running' || run.status === 'pending'
              ? 'The agent is collecting context, calling tools, and assembling a Markdown report.'
              : run.status === 'awaiting_approval'
                ? 'Review pending approvals on the left. After approval, this preview will update automatically.'
                : 'This run finished without a final summary payload. Open the full run trace to inspect tool outputs.'}
          </p>
        </div>
      ) : null}

      <KnowledgeEvidence toolCalls={toolCalls} />

      {chartPayload.map(chart => (
        <div key={chart.ticker}>
          <p className="text-xs text-blue-400 font-semibold mb-2">
            {chartTitlePrefix} · {chart.ticker}
          </p>
          <PriceChart data={chart.rows} ticker={chart.ticker} />
        </div>
      ))}

      {run && onOpenRun && (
        <button
          onClick={() => onOpenRun(run.id)}
          className="text-sm text-blue-300 underline hover:text-blue-200"
        >
          Open full run trace →
        </button>
      )}
    </div>
  )
}
