import { useState } from 'react'
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query'
import { useNavigate } from 'react-router-dom'
import { createTask, runTask, listTasks, listApprovals, getPrices } from '../api/client'
import StatusBadge from '../components/StatusBadge'
import ApprovalCard from '../components/ApprovalCard'
import PriceChart from '../components/PriceChart'
import { PlayCircle, ChevronRight } from 'lucide-react'

export default function AgentWorkspace() {
  const [title, setTitle] = useState('')
  const [description, setDescription] = useState('')
  const [chartTicker, setChartTicker] = useState('MSFT')
  const [activeRunId, setActiveRunId] = useState<string | null>(null)

  const navigate = useNavigate()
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

  const { data: priceData = [] } = useQuery({
    queryKey: ['prices', chartTicker],
    queryFn: () => getPrices(chartTicker, 30),
  })

  const createMutation = useMutation({
    mutationFn: async () => {
      const task = await createTask({ title, description })
      const run = await runTask(task.id)
      setActiveRunId(run.id)
      setTitle('')
      setDescription('')
      qc.invalidateQueries({ queryKey: ['tasks'] })
      return run
    },
  })

  const DEMO_TASKS = [
    {
      title: 'Analyze MSFT returns',
      description: 'Analyze MSFT performance over the past 30 days. Query price and PnL data, check the trading-system GitHub CI status, check k8s trading namespace health, then generate a comprehensive summary with key insights.',
    },
    {
      title: 'AAPL vs GOOGL comparison',
      description: 'Compare AAPL and GOOGL returns over the past 60 days. Query both tickers from the database, retrieve any relevant investment analysis SOPs, and summarize the findings.',
    },
  ]

  return (
    <div className="max-w-6xl mx-auto p-6 grid grid-cols-1 lg:grid-cols-3 gap-6">
      {/* Left column */}
      <div className="lg:col-span-2 space-y-6">
        {/* Task input */}
        <div className="bg-gray-900 rounded-lg p-5 border border-gray-700">
          <h2 className="text-white font-semibold mb-4">New Research Task</h2>

          <div className="mb-3 flex gap-2 flex-wrap">
            {DEMO_TASKS.map(dt => (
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
                <div key={task.id} className="p-4 flex items-center justify-between hover:bg-gray-800">
                  <div>
                    <p className="text-white text-sm font-medium">{task.title}</p>
                    <p className="text-gray-500 text-xs mt-0.5 line-clamp-1">{task.description}</p>
                    <p className="text-gray-600 text-xs mt-1">{new Date(task.created_at).toLocaleString()}</p>
                  </div>
                  <div className="flex items-center gap-3">
                    <StatusBadge status={task.status} />
                    <button
                      onClick={() => navigate(`/runs/${task.id}`)}
                      className="text-gray-400 hover:text-white"
                    >
                      <ChevronRight size={16} />
                    </button>
                  </div>
                </div>
              ))}
            </div>
          )}
        </div>
      </div>

      {/* Right column — chart */}
      <div className="space-y-4">
        <div className="bg-gray-900 rounded-lg p-4 border border-gray-700">
          <div className="flex items-center gap-2 mb-3">
            <label className="text-gray-400 text-sm">Ticker:</label>
            {['MSFT', 'AAPL', 'GOOGL'].map(t => (
              <button
                key={t}
                onClick={() => setChartTicker(t)}
                className={`text-xs px-2 py-1 rounded ${chartTicker === t ? 'bg-blue-600 text-white' : 'bg-gray-700 text-gray-300 hover:bg-gray-600'}`}
              >
                {t}
              </button>
            ))}
          </div>
          <PriceChart data={priceData} ticker={chartTicker} />
        </div>

        {activeRunId && (
          <div className="bg-gray-900 rounded-lg p-4 border border-blue-700">
            <p className="text-blue-400 text-sm font-medium mb-2">Active Run</p>
            <button
              onClick={() => navigate(`/runs/${activeRunId}`)}
              className="text-white text-sm underline hover:text-blue-300"
            >
              View run details →
            </button>
          </div>
        )}
      </div>
    </div>
  )
}
